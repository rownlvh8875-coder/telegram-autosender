"""Two-phase lookup and send. All actions are serialized by one event loop."""

import asyncio
import base64
import datetime
import hashlib
import io
import re
import secrets
import time
from pathlib import Path

from account import Account, account_name
from contacts import Notice, parse, require
from emoji_packs import EmojiShelf, entities
from telethon import errors, functions, types, utils
from vault import Vault


def timestamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def reason(exc):
    code = type(exc).__name__
    message = str(getattr(exc, "message", "")).upper()
    if (
        "PAYMENT_REQUIRED" in message
        or "ALLOW_PAYMENT" in message
        or "STARS" in message
        or "Paid" in code
    ):
        return "유료 메시지 대상입니다. 결제하지 않았습니다."
    return {
        "UserPrivacyRestrictedError": "상대방의 개인정보 보호 설정으로 제한됩니다.",
        "UserIsBlockedError": "계정 간 차단 설정을 확인하세요.",
        "YouBlockedUserError": "내 차단 목록을 확인하세요.",
        "ChatWriteForbiddenError": "메시지 작성 권한이 없습니다.",
        "InputUserDeactivatedError": "비활성화된 계정입니다.",
        "PeerIdInvalidError": "대상 계정을 다시 확인하세요.",
        "UserNotMutualContactError": "상호 연락처 조건을 충족하지 않습니다.",
        "PremiumAccountRequiredError": "프리미엄 계정이 필요합니다.",
        "MessageTooLongError": "문구가 너무 깁니다.",
        "PhoneNumberInvalidError": "전화번호 형식을 확인하세요.",
    }.get(code, "텔레그램 요청 거절 (" + code + ")")


class Attachment:
    def __init__(self, obj):
        require(
            isinstance(obj, dict) and isinstance(obj.get("data"), str),
            "첨부파일을 다시 선택하세요.",
        )
        name = obj.get("name")
        require(
            isinstance(name, str)
            and 0 < len(name) <= 160
            and not re.search(r'[<>:"/\\|?*\x00-\x1f\u202A-\u202E\u2066-\u2069]', name),
            "파일 이름을 확인하세요.",
        )
        ext = Path(name).suffix.lower()
        require(
            ext
            in (
                ".png",
                ".jpg",
                ".jpeg",
                ".pdf",
                ".xlsx",
                ".docx",
                ".pptx",
                ".txt",
                ".csv",
            ),
            "지원하지 않는 첨부 형식입니다.",
        )
        try:
            self.data = base64.b64decode(obj["data"], validate=True)
        except ValueError:
            raise Notice("첨부파일을 읽을 수 없습니다.") from None
        require(0 < len(self.data) <= 5242880, "빈 파일이거나 5MB보다 큽니다.")
        self.name = name
        self.key = hashlib.sha256(self.data).hexdigest()

    def public(self):
        return {"name": self.name, "size": len(self.data), "key": self.key}

    def stream(self):
        buf = io.BytesIO(self.data)
        buf.name = self.name
        return buf


class Batch:
    def __init__(self, vault=None):
        self.vault = vault or Vault()
        self.attachment = None
        self.scheduled = 0
        self.account = Account()
        self.shelf = EmojiShelf()
        self.source_custom = {}
        self.rows = []
        self.tag = ""
        self.job = ""
        self.progress = ""
        self.done = self.total = 0
        self.has_sent = False
        self.source_text = ""
        self.source_body = ""
        self.stop = asyncio.Event()
        self.task = None
        self.last_lookup = 0.0
        self.last_send = 0.0
        self.wait_until = 0.0
        self.restricted = False
        self.attempts = set()
        self.rev = 0
        self.checked_by = None
        self.lookup_interval = 3.2
        self.send_interval = 3.2

    def state(self, rev=-1):
        data = {
            **self.account.status(),
            "has_sent": self.has_sent,
            "done": self.done,
            "total": self.total,
            "job": self.job,
            "progress": self.progress,
            "scheduled": self.scheduled,
            "file": self.attachment.public() if self.attachment else None,
            "seconds": int(
                (max(0, self.total - self.done - 1))
                * (self.send_interval if self.job == "전송" else self.lookup_interval)
            )
            if self.job
            else 0,
            "tag": self.tag,
            "rev": self.rev,
        }
        if self.rev != rev:
            data["rows"] = [r.public() for r in self.rows]
        return data

    def fresh(self):
        self.tag = secrets.token_urlsafe(16)
        self.rev += 1

    def validate(self, p):
        require(
            self.tag and p.get("tag") == self.tag,
            "목록이 바뀌었습니다. 미리보기를 다시 확인하세요.",
        )

    def allowed(self):
        require(self.account.auth == "on", "먼저 본인 텔레그램을 연결하세요.")
        require(
            not self.restricted,
            "텔레그램이 이 계정의 요청을 제한했습니다. 앱에서 계정 상태를 확인하세요.",
        )
        require(
            time.monotonic() >= self.wait_until,
            f"텔레그램 요청 제한 중입니다. {int(self.wait_until - time.monotonic()) + 1}초 후 다시 시도하세요.",
        )

    def start(self, job, work):
        self.stop.clear()
        self.done = 0
        self.total = sum(
            r.state in ("조회 전", "미조회")
            if job == "조회"
            else r.state == "전송 대기"
            for r in self.rows
        )
        self.job = job
        self.progress = job + " 준비 중"
        self.task = asyncio.create_task(self.worker(work))

    async def worker(self, work):
        try:
            await work
        except Exception as exc:
            self.progress = "중단됨 · " + type(exc).__name__ + " · 결과를 확인하세요."
        finally:
            for r in self.rows:
                if self.job == "조회" and r.state == "조회 전":
                    r.mark("미조회", "조회가 중지되어 처리하지 않았습니다.")
                if r.state == "조회 중":
                    r.mark("조회 오류", "조회 중단")
                if r.state == "전송 중":
                    r.mark("결과 불명", "대화방에서 확인한 뒤 판단하세요.")
                if r.state == "전송 대기":
                    r.mark("미전송", "작업이 중단되었습니다.")
            self.job = ""
            self.scheduled = 0
            self.fresh()

    async def command(self, op, p):
        a = self.account
        if op == "state":
            response = self.state(p.get("rev", -1))
            if p.get("tag") != self.tag:
                response.update(
                    text=self.source_text,
                    body=self.source_body,
                    custom=self.source_custom,
                )
            return response
        if op == "stop":
            if self.job:
                self.stop.set()
                self.progress = "진행 중인 한 건을 마치고 중지합니다."
            return self.state()
        require(not self.job, "진행 중인 작업이 있습니다.")
        if op in ("preview", "clear") and "tag" in p and p["tag"] != self.tag:
            raise Notice("다른 창에서 명단이 변경되었습니다. 새로고침 후 확인하세요.")
        if op in ("emoji_packs", "emoji_page"):
            return await self.shelf.request(self, op, p)
        if op == "preview":
            marks = p.get("custom", {})
            rows = parse(p.get("text", ""), p.get("body", ""), custom=marks)
            obj = p.get("attachment")
            attachment = None
            if obj is not None:
                if self.attachment and obj == self.attachment.public():
                    attachment = self.attachment
                else:
                    attachment = Attachment(obj)
                require(
                    not any(len(r.body.encode("utf-16-le")) > 2048 for r in rows),
                    "파일을 첨부할 때는 각 문구를 1,024자 이내로 줄여 주세요.",
                )
            self.shelf.verify(a, rows)
            self.attachment = attachment
            self.rows = rows
            self.source_custom = marks
            self.source_text, self.source_body = p["text"], p.get("body", "")
            self.done = self.total = 0
            self.has_sent = False
            self.checked_by = None
            self.progress = "입력 확인 완료 · 아직 전화번호를 조회하지 않았습니다."
            self.fresh()
        elif op == "clear":
            self.rows = []
            self.progress = ""
            self.done = self.total = 0
            self.has_sent = False
            self.source_text = self.source_body = ""
            self.source_custom = {}
            self.attachment = None
            self.checked_by = None
            self.fresh()
        elif op == "login":
            require(a.auth == "off", "이미 연결 중입니다.")
            a.auth = "connecting"
            a.task = asyncio.create_task(a.login(p))
        elif op == "password":
            require(a.auth == "password" and p.get("pw"), "비밀번호를 입력하세요.")
            a.auth = "connecting"
            a.task = asyncio.create_task(a.password(p["pw"]))
        elif op in ("cancel", "logout", "forget"):
            if op == "forget":
                require(a.auth == "off", "현재 연결부터 종료하세요.")
                a.forget()
                a.warning = ""
            else:
                if op == "cancel":
                    require(a.auth != "on", "계정이 이미 연결되었습니다.")
                a.auth = "closing"
                await a.cancel(forget=op == "logout")
                self.shelf = EmojiShelf()
                self.checked_by = None
                for r in self.rows:
                    r.peer = None
                    if r.state == "전송 가능":
                        r.mark("조회 전")
                self.fresh()
        elif op == "lookup":
            self.allowed()
            self.validate(p)
            require(
                any(r.state in ("조회 전", "미조회") for r in self.rows),
                "조회할 번호가 없습니다.",
            )
            self.shelf.verify(a, self.rows)
            self.checked_by = a.me.id
            self.start("조회", self.lookup())
        elif op == "test_send":
            self.allowed()
            self.validate(p)
            idx = p.get("id")
            require(
                p.get("confirm") is True
                and type(idx) is int
                and 1 <= idx <= len(self.rows),
                "시험 문구를 확인하세요.",
            )
            r = self.rows[idx - 1]
            require(r.state != "입력 오류" and r.body, "문구의 입력 오류를 수정하세요.")
            self.shelf.verify(a, [r])
            require(
                time.monotonic() >= self.last_send + self.send_interval,
                "잠시 후 다시 시도하세요.",
            )
            self.last_send = time.monotonic()
            try:
                sent = await self.deliver(types.InputPeerSelf(), r)
                require(
                    getattr(sent, "id", None),
                    "결과를 확인하지 못했습니다. 내 저장한 메시지를 확인하세요.",
                )
            except (errors.FloodError, errors.PeerFloodError) as exc:
                raise Notice(self.limit(exc)) from None
            except Notice:
                raise
            except Exception:
                raise Notice(
                    "시험 전송 결과를 확인하지 못했습니다. 텔레그램의 저장한 메시지를 먼저 확인하세요."
                ) from None
        elif op == "send":
            self.allowed()
            self.validate(p)
            require(self.checked_by == a.me.id, "계정이 바뀌었습니다. 다시 조회하세요.")
            ids = p.get("ids")
            require(
                p.get("confirm") is True and isinstance(ids, list) and ids,
                "발송 명단과 문구를 확인하세요.",
            )
            eligible = {
                r.idx: r for r in self.rows if r.state == "전송 가능" and r.peer
            }
            require(
                all(type(i) is int and i in eligible for i in ids)
                and len(ids) == len(set(ids)),
                "전송 대상이 바뀌었습니다.",
            )
            self.shelf.verify(a, [eligible[i] for i in ids])
            require(
                not any(eligible[i].mismatch for i in ids)
                or p.get("acceptNames") is True,
                "표시 이름이 다른 대상을 확인하세요.",
            )
            when = p.get("scheduled", 0)
            require(
                type(when) is int
                and (when == 0 or time.time() + 2 <= when <= time.time() + 7 * 86400),
                "예약은 지금부터 7일 이내의 미래 시각으로 지정하세요.",
            )
            self.scheduled = when
            selected = set(ids)
            self.has_sent = True
            for i, r in eligible.items():
                if i not in selected:
                    r.mark("선택 제외", "사용자가 제외했습니다.")
                else:
                    r.mark("전송 대기")
            self.fresh()
            self.start(
                "전송", self.send([r for r in self.rows if r.state == "전송 대기"])
            )
        else:
            raise Notice("알 수 없는 요청입니다.")
        return self.state()

    async def paused(self, until):
        if self.stop.is_set():
            return True
        delay = until - time.monotonic()
        if delay > 0:
            try:
                await asyncio.wait_for(self.stop.wait(), delay)
            except TimeoutError:
                pass
        return self.stop.is_set()

    async def deliver(self, peer, r):
        extra = {}
        if self.attachment:
            extra = dict(file=self.attachment.stream(), force_document=True)
        return await asyncio.wait_for(
            self.account.client.send_message(
                peer,
                r.body,
                parse_mode=None,
                formatting_entities=entities(r),
                link_preview=False,
                clear_draft=False,
                allow_paid_stars=None,
                allow_paid_floodskip=False,
                **extra,
            ),
            55 if extra else 35,
        )

    def fingerprint(self, r):
        parts = (
            self.account.me.id,
            r.peer.user_id,
            hashlib.sha256(r.body.encode()).digest(),
            tuple(tuple(mark) for mark in r.custom),
            (self.attachment.key, self.attachment.name) if self.attachment else None,
        )
        return hashlib.sha256(repr(parts).encode()).hexdigest()

    def drop_attempt(self, fp):
        self.vault.record(fp, remove=True)
        self.attempts.discard(fp)

    def limit(self, ex):
        if isinstance(ex, errors.FloodError) and getattr(ex, "seconds", 0) > 0:
            self.wait_until = time.monotonic() + ex.seconds
            return f"텔레그램에서 {ex.seconds}초 대기를 요청했습니다. 자동 재시도하지 않습니다."
        self.restricted = True
        return "텔레그램 요청 제한으로 중단했습니다. 앱에서 계정 상태를 확인하세요."

    async def lookup(self):
        pending = [r for r in self.rows if r.state in ("조회 전", "미조회")]
        found = {r.peer.user_id: r.idx for r in self.rows if r.peer}
        for i, r in enumerate(pending, 1):
            self.progress = f"전화번호 조회 중  {i} / {len(pending)}"
            if await self.paused(self.last_lookup + self.lookup_interval):
                self.progress = "조회 중지 · 이미 확인한 대상만 선택하거나 나머지를 계속 조회하세요."
                return
            r.mark("조회 중")
            self.rev += 1
            self.last_lookup = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    self.account.client(
                        functions.contacts.ResolvePhoneRequest(phone=r.phone)
                    ),
                    25,
                )
                user = next(
                    (
                        u
                        for u in result.users
                        if isinstance(u, types.User)
                        and isinstance(result.peer, types.PeerUser)
                        and u.id == result.peer.user_id
                    ),
                    None,
                )
                if (
                    not user
                    or user.deleted
                    or user.bot
                    or user.is_self
                    or user.id == self.account.me.id
                ):
                    r.mark(
                        "조회 제외",
                        "비활성 계정, 봇 또는 본인 등 전송 대상이 아닙니다.",
                    )
                elif (user.send_paid_messages_stars or 0) > 0:
                    r.mark(
                        "유료 제외",
                        "유료 메시지 대상입니다. 전송하거나 결제하지 않습니다.",
                    )
                elif user.scam or user.fake:
                    r.mark("조회 제외", "텔레그램이 주의를 표시한 계정입니다.")
                elif user.id in found:
                    r.mark("중복 제외", f"{found[user.id]}번과 같은 계정입니다.")
                else:
                    r.profile = account_name(user)
                    if user.username:
                        r.profile += "  @" + user.username
                    peer = utils.get_input_peer(user)
                    require(
                        isinstance(peer, types.InputPeerUser),
                        "개인 계정 정보를 확인할 수 없습니다.",
                    )
                    r.peer = peer
                    found[user.id] = r.idx
                    r.mismatch = bool(
                        r.name
                        and "".join(r.name.split()).casefold()
                        != "".join(account_name(user).split()).casefold()
                    )
                    fp = self.fingerprint(r)
                    if fp in self.attempts or self.vault.seen(fp):
                        r.mark(
                            "기전송 제외",
                            "같은 계정에 같은 내용을 요청한 기록이 있습니다. 대화방을 확인하세요.",
                        )
                    else:
                        r.mark("전송 가능", "표시 이름과 대상을 대조하세요.")
            except errors.PhoneNotOccupiedError:
                r.mark(
                    "조회 불가",
                    "미가입 또는 전화번호 검색 제한 등으로 찾지 못했습니다.",
                )
            except (errors.FloodError, errors.PeerFloodError) as ex:
                self.progress = self.limit(ex)
                r.mark("요청 제한", self.progress)
                return
            except (errors.BadRequestError, errors.ForbiddenError) as ex:
                r.mark("조회 오류", reason(ex))
            except (Notice, TypeError, ValueError):
                r.mark("조회 오류", "계정 정보를 확인할 수 없습니다.")
            except Exception as ex:
                self.progress = (
                    "조회 중단 · 로그인 및 네트워크 연결을 확인하세요. ("
                    + type(ex).__name__
                    + ")"
                )
                r.mark("조회 오류", self.progress)
                return
            finally:
                self.done += 1
                r.when = timestamp()
                self.rev += 1
        self.progress = "조회 완료 · 텔레그램 표시 이름과 전송 대상을 대조하세요."

    async def send(self, targets):
        if self.scheduled:
            self.progress = "예약 대기 중 · PC와 프로그램을 켜 두세요."
            while self.scheduled > time.time():
                if await self.paused(
                    time.monotonic() + min(1, self.scheduled - time.time())
                ):
                    self.progress = "예약을 취소했습니다."
                    return
            if time.time() - self.scheduled > 60:
                self.progress = "예약 시각을 1분 넘겨 전송을 취소했습니다."
                return
            self.scheduled = 0
            self.allowed()
        for n, r in enumerate(targets, 1):
            self.progress = f"개별 전송 중  {n} / {len(targets)}"
            if await self.paused(self.last_send + self.send_interval):
                self.progress = (
                    "전송을 중지했습니다. 처리하지 않은 행은 미전송으로 표시합니다."
                )
                return
            fp = self.fingerprint(r)
            if fp in self.attempts or self.vault.seen(fp):
                r.mark("기전송 제외", "이번 실행 중 같은 문구를 요청했습니다.")
                continue
            try:
                self.vault.record(fp)
            except Exception:
                self.progress = "중복 방지 기록을 저장할 수 없어 전송을 중지했습니다."
                return
            self.attempts.add(fp)
            r.mark("전송 중")
            self.rev += 1
            self.last_send = time.monotonic()
            try:
                result = await self.deliver(r.peer, r)
                if not getattr(result, "id", None):
                    raise TimeoutError
                r.mark("전송 완료", "텔레그램 서버 접수 · 기기 수신 및 읽음 미확인")
            except (errors.FloodError, errors.PeerFloodError) as ex:
                self.drop_attempt(fp)
                self.progress = self.limit(ex)
                r.mark("요청 제한", self.progress)
                return
            except (errors.BadRequestError, errors.ForbiddenError) as ex:
                self.drop_attempt(fp)
                r.mark("전송 실패", reason(ex))
            except Exception as ex:
                if getattr(ex, "code", None) == 406 and (
                    "PAYMENT" in str(getattr(ex, "message", ""))
                    or "PREMIUM" in str(getattr(ex, "message", ""))
                ):
                    self.drop_attempt(fp)
                    r.mark("전송 실패", reason(ex))
                    continue
                self.progress = "전송 중단 · 결과 불명 건은 대화방에서 직접 확인하세요."
                r.mark(
                    "결과 불명",
                    "응답 미확인 ("
                    + type(ex).__name__
                    + "). 재전송 전 대화방을 확인하세요.",
                )
                return
            finally:
                self.done += 1
                r.when = timestamp()
                self.rev += 1
        self.progress = (
            "작업 완료 · 확인이 필요한 연락처는 결과표에서 따로 볼 수 있습니다."
        )
