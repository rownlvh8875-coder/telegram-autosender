"""Local recipient validation and Excel import/export. No network calls."""

import csv
import io
import re
from dataclasses import dataclass, field
from zipfile import ZipFile

from defusedxml.ElementTree import iterparse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


class Notice(Exception):
    """Message safe to show to the user."""


def require(condition, message):
    if not condition:
        raise Notice(message)


def clean(x):
    return re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", str(x) if x is not None else ""
    ).strip()


def normalize(raw):
    num = re.sub(r"[\s().-]", "", raw.strip().lstrip("'"))
    if re.fullmatch(r"10[0-9]{8}", num):
        num = "0" + num
    if re.fullmatch(r"010[0-9]{8}", num):
        return "+82" + num[1:]
    if re.fullmatch(r"\+?8210[0-9]{8}", num):
        return "+" + num.lstrip("+")
    if not num.startswith("+82") and re.fullmatch(r"\+[1-9][0-9]{7,14}", num):
        return num
    return ""


def display(num):
    return "010-" + num[5:9] + "-" + num[9:] if num.startswith("+8210") else num


def from_file(data, ext, info=None):
    require(0 < len(data) <= 5 * 1024 * 1024, "빈 파일이거나 용량이 5MB를 넘습니다.")
    if ext == "xlsx":
        try:
            with ZipFile(io.BytesIO(data)) as z:
                require(
                    len(z.infolist()) < 2048
                    and sum(i.file_size for i in z.infolist()) <= 32 * 1024**2,
                    "엑셀 파일이 너무 큽니다. 필요한 열만 복사해서 붙여넣으세요.",
                )
            wb = load_workbook(
                io.BytesIO(data), read_only=True, data_only=False, keep_links=False
            )
            try:
                sheet = wb.worksheets[0]
                require(
                    sheet.sheet_state == "visible",
                    "첫 시트를 보이게 하거나 대상자만 복사해 붙여넣으세요.",
                )

                # Read hidden flags separately so the workbook remains read-only and bounded.
                hidden = set()
                with (
                    ZipFile(io.BytesIO(data)) as archive,
                    archive.open(sheet._worksheet_path) as source,
                ):
                    for _, el in iterparse(source, events=("end",)):
                        if el.tag.endswith("}row") and (
                            el.get("hidden") in ("1", "true", "True")
                            or el.get("ht") in ("0", "0.0")
                        ):
                            hidden.add(int(el.get("r")))
                        if el.tag.endswith("}sheetFormatPr") and el.get(
                            "zeroHeight"
                        ) in ("1", "true", "True"):
                            raise Notice(
                                "기본 행 높이가 숨김입니다. 표시된 행만 복사해 주세요."
                            )
                        el.clear()
                if info is not None:
                    info["hidden"] = len(hidden)

                def lines():
                    sheet.reset_dimensions()
                    for k, cells in enumerate(sheet.iter_rows(max_col=8)):
                        require(k <= 10000, "첫 시트의 사용 범위를 줄여 주세요.")
                        if k + 1 in hidden:
                            continue
                        require(
                            not any(c.data_type == "f" for c in cells),
                            "수식이 있습니다. 값으로 붙여넣어 주세요.",
                        )
                        yield [clean(c.value) for c in cells]

                return to_text(lines())
            finally:
                wb.close()
        except Notice:
            raise
        except Exception:
            raise Notice(
                "첫 번째 시트를 읽을 수 없습니다. 암호를 풀거나 엑셀에서 복사해 주세요."
            )
    require(ext in ("csv", "tsv", "txt"), "xlsx, csv, tsv, txt 파일을 선택하세요.")
    for enc in ("utf-8-sig", "cp949"):
        try:
            text = data.decode(enc)
            if ext == "txt":
                return text
            return to_text(
                csv.reader(io.StringIO(text), delimiter="\t" if ext == "tsv" else ",")
            )
        except UnicodeDecodeError:
            pass
        except csv.Error:
            raise Notice("파일 열 구분을 확인하세요.")
    raise Notice("UTF-8 또는 한글 인코딩으로 저장하세요.")


def to_text(lines):
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    for cells in lines:
        values = list(map(clean, cells))
        while values and not values[-1]:
            values.pop()
        if not values:
            continue
        require(
            len(values) <= 7,
            "최대 7열입니다. 입력 예시의 열 구성을 확인하세요.",
        )
        writer.writerow(values)
        require(out.tell() <= 1_000_000, "불러올 데이터가 너무 큽니다.")
    require(out.tell(), "첫 시트에 연락처가 없습니다.")
    return out.getvalue().rstrip("\n")


@dataclass
class Row:
    idx: int
    name: str
    raw: str
    phone: str
    body: str
    state: str = "조회 전"
    note: str = ""
    profile: str = ""
    when: str = ""
    custom: list = field(default_factory=list)
    company: str = ""
    title: str = ""
    group: str = ""
    mismatch: bool = False
    mode: str = ""
    peer: object = field(default=None, repr=False)

    def mark(self, state, note=""):
        self.state, self.note = state, note

    def public(self):
        return {
            "idx": self.idx,
            "name": self.name,
            "phone": display(self.phone) if self.phone else self.raw,
            "body": self.body,
            "custom": self.custom,
            "company": self.company,
            "title": self.title,
            "group": self.group,
            "mismatch": self.mismatch,
            "mode": self.mode,
            "state": self.state,
            "note": self.note,
            "profile": self.profile,
            "when": self.when,
        }


def records_from_text(text):
    """Convert Excel clipboard or file rows to unexpanded cell values."""
    require(isinstance(text, str) and len(text) <= 1_000_000, "목록이 너무 큽니다.")
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    delim = "\t" if "\t" in text else ","
    records = []
    headers = None
    aliases = {
        "이름": 0,
        "성명": 0,
        "name": 0,
        "전화번호": 1,
        "연락처": 1,
        "휴대폰": 1,
        "핸드폰": 1,
        "휴대폰번호": 1,
        "핸드폰번호": 1,
        "phone": 1,
        "mobile": 1,
        "개별문구": 2,
        "메시지": 2,
        "개별메시지": 2,
        "회사명": 3,
        "회사": 3,
        "업체명": 3,
        "직급": 4,
        "직책": 4,
        "그룹": 5,
        "분류": 5,
        "방식": 6,
        "문구방식": 6,
    }
    try:
        for cells in csv.reader(io.StringIO(text), delimiter=delim, strict=True):
            cells = [clean(c) for c in cells]
            if not any(cells):
                continue
            require(len(cells) <= 7, "최대 7열입니다. 입력 예시를 확인하세요.")
            if not records and headers is None:
                indexes = [aliases.get(c.replace(" ", "").lower()) for c in cells]
                if 1 in indexes:
                    # Ignore unnamed trailing columns from the clipboard.
                    while (
                        indexes and indexes[-1] is None and not cells[len(indexes) - 1]
                    ):
                        indexes.pop()
                    require(
                        None not in indexes and len(set(indexes)) == len(indexes),
                        "첫 행의 제목이 중복되거나 알 수 없는 열이 있습니다. 입력 예시를 확인하세요.",
                    )
                    headers = indexes
                    continue
            if headers is not None:
                require(
                    not any(cells[len(headers) :]), "제목이 없는 열에 값이 있습니다."
                )
                row = [""] * 7
                for pos, value in zip(headers, cells):
                    row[pos] = value
                cells = row
            if len(cells) == 1:
                name, raw, override = "", cells[0], ""
                if not normalize(raw):
                    match = re.fullmatch(r"(.+?)\s+(\+?[0-9][0-9 ().-]+)", raw)
                    if match and normalize(match[2]):
                        name, raw = match[1], match[2]
            else:
                name, raw = cells[:2]
                override = cells[2] if len(cells) >= 3 else ""
            require(
                len(name) <= 100 and len(raw) <= 80 and "\n" not in raw + name,
                "이름 또는 전화번호 열을 확인하세요. 번호만 입력하거나 이름을 첫 열에 넣어 주세요.",
            )
            extra = cells[3:]
            records.append(
                (name, raw, override, *extra) if any(extra) else (name, raw, override)
            )
    except csv.Error:
        raise Notice("따옴표 또는 열 구분이 잘못되었습니다.")
    require(len(records) <= 10000, "한 번에 10,000행 이하로 입력하세요.")
    return records


def grid_records(data):
    # Grid cells are literal. In particular never re-interpret a name as a header.
    if isinstance(data, str):
        data = [list(row) for row in records_from_text(data)]
    require(
        isinstance(data, list) and len(data) <= 10000,
        "한 번에 10,000행 이하로 입력하세요.",
    )
    size = 0
    records = []
    for row in data:
        require(
            isinstance(row, list)
            and 3 <= len(row) <= 7
            and all(isinstance(x, str) for x in row),
            "연락처 표를 확인하세요.",
        )
        size += sum(map(len, row))
        require(size <= 1_000_000, "목록이 너무 큽니다.")
        name, raw, override, company, title, group, mode = map(
            clean, row + [""] * (7 - len(row))
        )
        require(
            max(len(company), len(title), len(group)) <= 100
            and not any(c in company + title + group for c in "\n\t\r"),
            "회사명·직급·그룹은 한 줄에 각각 100자까지 입력하세요.",
        )
        require(
            mode in ("", "추가", "대체", "자동"),
            "개별 문구 방식은 추가, 대체, 자동 중 선택하세요.",
        )
        require(
            len(name) <= 100
            and len(raw) <= 80
            and not any(c in name + raw for c in "\r\n\t"),
            "이름과 전화번호 칸을 확인하세요.",
        )
        if any([name, raw, override, company, title, group]):
            records.append((name, raw, override, company, title, group, mode))
    return records


TOKEN = re.compile(r"\{(이름|회사명|직급|그룹)\}")


def expand(msg, fields, spans):
    """Telegram measures offsets in UTF-16 units, as do textarea selections."""

    def fill(piece):
        return TOKEN.sub(lambda m: fields[m[1]], piece)

    if not spans:
        return fill(msg), []
    invalid = "커스텀 이모티콘 위치가 바뀌었습니다. 이모티콘을 다시 선택하세요."
    require(
        isinstance(spans, list) and len(spans) <= 100,
        "커스텀 이모티콘은 문구당 100개까지 넣을 수 있습니다.",
    )
    raw = msg.encode("utf-16-le")
    parts = []
    result = []
    cursor = units = 0
    for mark in spans:
        require(isinstance(mark, list) and len(mark) == 3, invalid)
        start, alt, key = mark
        require(
            type(start) is int
            and cursor <= start <= len(raw) // 2
            and isinstance(alt, str)
            and 0 < len(alt) <= 32
            and isinstance(key, str)
            and re.fullmatch(r"-?[0-9]{1,20}", key),
            invalid,
        )
        data = alt.encode("utf-16-le")
        require(raw[2 * start : 2 * start + len(data)] == data, invalid)
        try:
            piece = fill(raw[cursor * 2 : start * 2].decode("utf-16-le"))
        except UnicodeDecodeError:
            raise Notice(invalid) from None
        units += len(piece.encode("utf-16-le")) // 2
        result.append([units, alt, key])
        parts.extend([piece, alt])
        cursor = start + len(data) // 2
        units += len(data) // 2
    parts.append(fill(raw[2 * cursor :].decode("utf-16-le")))
    return "".join(parts), result


def parse(text, template, *, draft=False, custom=None):
    custom = custom or {}
    require(isinstance(custom, dict), "이모티콘을 다시 확인하세요.")
    require(isinstance(template, str), "문구를 확인하세요.")
    template = clean(template)
    records = grid_records(text)
    require(records, "받는 사람 표에 전화번호를 입력하세요.")
    require(
        draft or template or any(row[2] for row in records),
        "전송할 메시지를 입력하세요.",
    )
    seen = {}
    has_content = bool(template or any(record[2] for record in records))
    rows = []
    for idx, (name, raw, override, company, title, group, mode) in enumerate(
        records, 1
    ):
        num = normalize(raw)
        fields = {"이름": name, "회사명": company, "직급": title, "그룹": group}
        if mode in ("", "자동"):
            mode = (
                "추가"
                if override
                and not any(c.isalnum() for c in re.sub("[0-9]️?⃣", "", override))
                else "대체"
            )
        append = bool(override and template and mode == "추가")
        msg = template + " " + override if append else override or template
        require(
            len(msg) <= 20000, "너무 긴 문구가 있습니다. 최대 4,096자로 줄여 주세요."
        )
        if append:
            body, marks = expand(template, fields, custom.get("0"))
            tail, end = expand(override, fields, custom.get(str(idx)))
            shift = len(body.encode("utf-16-le")) // 2 + 1
            body += " " + tail
            marks.extend([[offset + shift, alt, key] for offset, alt, key in end])
        else:
            body, marks = expand(msg, fields, custom.get(str(idx) if override else "0"))
        missing = next((k for k in TOKEN.findall(msg) if not fields[k]), None)
        if len(body) > 4096:
            body = body[:4097]
        r = Row(
            idx,
            name,
            raw,
            num,
            body,
            company=company,
            title=title,
            group=group,
            mode="추가" if append else "대체" if override else "공통",
            custom=marks if len(body) <= 4096 else [],
        )
        if normalize(name):
            r.mark(
                "입력 오류",
                "전화번호를 이름 칸에 넣었습니다. 한 줄에 한 명씩 입력하세요.",
            )
        elif not num:
            r.mark("입력 오류", "010 번호 11자리 또는 +국가번호 형식을 확인하세요.")
        elif num in seen:
            r.mark(
                "중복 제외", f"{seen[num]}번과 동일한 번호입니다. 첫 행만 사용합니다."
            )
        elif missing:
            r.mark(
                "입력 오류",
                f"{missing} 칸을 채우거나 {{{missing}}} 표시를 지워 주세요.",
            )
        elif len(marks) > 100:
            r.mark("입력 오류", "합친 문구의 커스텀 이모티콘은 100개까지 가능합니다.")
        elif not body.strip() and (not draft or has_content):
            r.mark("입력 오류", "전송할 문구가 비어 있습니다.")
        elif len(body.encode("utf-16-le")) > 8192:
            r.mark(
                "입력 오류",
                "문구를 줄여 주세요. 최대 4,096자이며 일부 이모지는 2자로 계산합니다.",
            )
        if num:
            seen.setdefault(num, idx)
        rows.append(r)
    return rows


def draft_preview(text, body, index, custom=None):
    if text == [] or isinstance(text, str) and not text.strip():
        return {
            "count": 0,
            "ready": 0,
            "errors": 0,
            "repeated": 0,
            "index": 0,
            "row": None,
        }
    rows = parse(text, body, draft=True, custom=custom)
    i = max(0, min(index, len(rows) - 1))
    return {
        "count": len(rows),
        "ready": sum(r.state == "조회 전" for r in rows),
        "errors": sum(r.state == "입력 오류" for r in rows),
        "repeated": sum(r.state == "중복 제외" for r in rows),
        "index": i,
        "row": rows[i].public(),
        "issues": [[r.idx - 1, r.state, r.note] for r in rows if r.state != "조회 전"],
    }


def report(rows):
    # Only values, never Excel formulas, hyperlinks or API identifiers.
    wb = Workbook()
    wb.remove(wb.active)
    fields = [
        "순번",
        "이름",
        "전화번호",
        "텔레그램 표시 이름",
        "상태",
        "사유 및 확인 사항",
        "처리 시각 (PC)",
        "회사명",
        "직급",
        "그룹",
    ]
    for title, group in [
        (
            "확인 필요",
            [
                r
                for r in rows
                if r.state
                not in (
                    "조회 전",
                    "전송 가능",
                    "전송 완료",
                    "중복 제외",
                    "선택 제외",
                    "기전송 제외",
                )
            ],
        ),
        ("전체 결과", rows),
    ]:
        sh = wb.create_sheet(title)
        sh.sheet_view.showGridLines = False
        sh.freeze_panes = "D2"
        for j, n in enumerate([8, 19, 23, 29, 17, 58, 24, 24, 16, 18], 1):
            sh.column_dimensions[get_column_letter(j)].width = n
        sh.append(fields)
        for r in group:
            sh.append(
                [
                    r.idx,
                    r.name,
                    display(r.phone) if r.phone else r.raw,
                    r.profile,
                    r.state,
                    r.note,
                    r.when,
                    r.company,
                    r.title,
                    r.group,
                ]
            )
        for i, cells in enumerate(sh, 1):
            sh.row_dimensions[i].height = 30 if i == 1 else 42
            for c in cells:
                if isinstance(c.value, str):
                    c.data_type = "s"
                bg = "164966" if i == 1 else ("EEF6FA" if i % 2 == 0 else "FFFFFF")
                fg = "FFFFFF" if i == 1 else "22394E"
                if c.column == 5 and i > 1:
                    fg = "087558" if c.value == "전송 완료" else "984115"
                c.fill = PatternFill("solid", fgColor=bg)
                c.font = Font(
                    name="맑은 고딕", size=10, bold=(i == 1 or c.column == 5), color=fg
                )
                c.alignment = Alignment(
                    vertical="center",
                    horizontal="left" if i > 1 and c.column in (2, 4, 6) else "center",
                    wrap_text=True,
                )
                if c.column == 3:
                    c.number_format = "@"
        sh.auto_filter.ref = sh.dimensions
        sh.print_title_rows = "1:1"
        sh.sheet_properties.pageSetUpPr.fitToPage = True
        sh.page_setup.orientation = "landscape"
        sh.page_setup.paperSize = sh.PAPERSIZE_A4
        sh.page_setup.fitToWidth = 1
        sh.page_setup.fitToHeight = 0
    data = io.BytesIO()
    wb.save(data)
    return data.getvalue()
