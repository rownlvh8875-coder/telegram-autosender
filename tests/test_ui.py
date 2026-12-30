"""Offline browser tests for the local app, including the packaged dependencies."""

import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx
from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright


def server(auth):
    # Keep the sample server and any saved sessions separate.
    args = [
        os.environ.get("TEST_PYTHON", sys.executable),
        "-B",
        "-X",
        "utf8",
        "-u",
        "tests/sample.py",
    ]
    if auth:
        args.append("auth")
    env = {
        **os.environ,
        "PYTHONPATH": os.environ.get(
            "TEST_APP_PATH", os.environ.get("PYTHONPATH", "app")
        ),
    }
    svc = subprocess.Popen(
        args, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env
    )
    for line in svc.stdout:
        if line.strip().startswith("http"):
            return svc, line.strip()
    raise RuntimeError("Local test server did not start.")


def grid_tests(p):
    def field(label):
        return p.get_by_label(label, exact=True)

    def paste(label, text):
        f = field(label)
        f.focus()
        f.evaluate(
            """(element, value) => {
          const dt=new DataTransfer();dt.setData('text/plain',value);
          element.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));
        }""",
            text,
        )

    assert p.locator("#contacts tr").count() == 5
    p.click("#account")
    expect(p.locator("#intro a").first).to_have_attribute(
        "href", "https://my.telegram.org/apps"
    )
    expect(p.locator("#intro a").last).to_have_attribute(
        "href", "https://core.telegram.org/api/obtaining_api_id"
    )
    p.click("#qrstart")
    expect(p.locator("#warning")).to_contain_text("api_id")
    p.fill("#apiid", "123")
    p.click("#qrstart")
    expect(p.locator("#warning")).to_contain_text("api_hash")
    p.click("#authdialog button.icon")
    p.click("#updates")
    expect(p.locator("#versionText")).to_contain_text("v2.1.0")
    expect(p.locator("#installUpdate")).to_be_hidden()
    calls = []

    def simulate_update(route):
        msg = route.request.post_data_json
        if msg["op"] not in ["update_check", "update_install"]:
            return route.continue_()
        calls.append(msg["op"])
        if msg["op"] == "update_install":
            assert msg["confirm"] is True and msg["version"] == "v9.9.9"
            route.fulfill(
                status=400,
                content_type="application/json",
                body=json.dumps({"error": "파일 검증에 실패했습니다."}),
            )
        else:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {
                        "current": "v2.1.0",
                        "available": "v9.9.9",
                        "automatic": False,
                        "portable": True,
                    }
                ),
            )

    p.route("**/api", simulate_update)
    p.click("#checkUpdates")
    expect(p.locator("#updateStatus")).to_contain_text("v9.9.9")
    p.click("#installUpdate")
    p.click("#noBtn")
    assert calls == ["update_check"]
    p.click("#installUpdate")
    p.click("#yesBtn")
    expect(p.locator("#updateStatus")).to_contain_text("검증에 실패")
    assert calls == ["update_check", "update_install"]
    p.unroute("**/api", simulate_update)
    p.click("#closeUpdates")
    field("1행 이름").fill("첫째")
    p.keyboard.press("Tab")
    expect(field("1행 전화번호")).to_be_focused()
    field("1행 전화번호").fill("01000000000")
    p.keyboard.press("Enter")
    expect(field("2행 전화번호")).to_be_focused()
    paste(
        "2행 이름",
        '이름\t전화번호\t개별 문구\r\n둘째\t01000000001\t"안녕, {이름}\n두 번째 줄"\r\n셋째\t01000000002\t',
    )
    expect(p.locator("#rcount")).to_have_text("3명")
    expect(p.locator("#bubble")).to_contain_text("안녕, 둘째")
    field("2행 개별 문구").focus()
    expect(field("2행 개별 문구")).to_have_value("안녕, {이름}\n두 번째 줄")
    paste("2행 전화번호", "01000000004\n01000000005")
    p.click("#noBtn")
    expect(field("2행 전화번호")).to_have_value("01000000001")
    paste("2행 전화번호", "01000000004\n01000000005")
    p.click("#yesBtn")
    expect(field("2행 전화번호")).to_have_value("01000000004")
    expect(field("2행 이름")).to_have_value("둘째")
    p.click("#addRow")
    expect(field("6행 이름")).to_be_focused()
    field("6행 전화번호").fill("01000000000")
    expect(p.locator("#dupCount")).to_have_text("1")
    p.click("#toDup")
    expect(field("6행 전화번호")).to_be_focused()
    p.click('[aria-label="6행 삭제"]')
    p.click("#yesBtn")
    expect(p.locator("#dupCount")).to_have_text("0")
    p.fill("#body", "{이름}님")
    p.click("#preview")
    expect(p.locator("#total")).to_have_text("3")
    p.reload(wait_until="networkidle")
    p.click("#edit")
    expect(field("2행 개별 문구")).to_have_value("안녕, {이름}\n두 번째 줄")
    field("2행 개별 문구").fill("")
    expect(p.locator("#bubble")).to_have_text("둘째님")
    p.click("#empty")
    p.click("#yesBtn")
    expect(p.locator("#rcount")).to_have_text("0명")
    print(
        "PASS grid, keyboard, multiline paste, edit, restore, API help, version dialog"
    )


def emoji_tests(p, auth):
    body = p.locator("#body")
    p.get_by_label("1행 이름", exact=True).fill("별")
    p.get_by_label("1행 전화번호", exact=True).fill("01000000000")
    p.get_by_label("2행 전화번호", exact=True).fill("01000000002")
    body.fill("  {이름}님!")
    p.locator(".quickEmoji").first.click()
    expect(body).to_have_value("  {이름}님!😊")
    body.evaluate("(el)=>el.setSelectionRange(7,8)")
    p.click("#emoticons")
    expect(p.locator("#emojiSearch")).to_be_focused()
    p.fill("#emojiSearch", "축하")
    expect(p.locator(".emojiSection")).to_contain_text("검색 결과")
    p.locator("#emojiTiles .emojiTile").filter(has_text="🎉").first.click()
    expect(body).to_have_value("  {이름}님🎉😊")
    p.click("#emojiUndo")
    expect(body).to_have_value("  {이름}님!😊")
    p.select_option("#emojiTone", "3")
    p.fill("#emojiSearch", "확인")
    p.locator("#emojiTiles .emojiTile").filter(has_text="👍🏽").first.click()
    expect(body).to_have_value("  {이름}님👍🏽😊")
    p.click("#emojiTelegram")
    if auth:
        expect(p.locator("#emojiPack")).to_have_value("710")
        expect(p.locator("#emojiTiles .emojiTile").nth(1)).to_be_disabled()
        p.locator("#emojiTiles .emojiTile").first.click()
        expect(p.locator("#emojiSample .inTextEmoji")).to_have_text("🎉")
    else:
        expect(p.locator("#emojiLogin")).to_be_visible()
    p.click("#emojiDone")
    expect(body).to_be_focused()
    body.press("Home")
    p.keyboard.insert_text("  📢")
    if auth:
        expect(p.locator("#bubble .inTextEmoji")).to_have_text("🎉")
    field = p.get_by_label("2행 개별 문구", exact=True)
    field.fill("  별도 ")
    p.get_by_label("2행 이모티콘", exact=True).click()
    expect(p.locator("#emojiTarget")).to_contain_text("2행")
    if auth:
        p.click("#emojiTelegram")
    else:
        expect(p.locator("#emojiTiles")).to_contain_text("최근 사용")
    p.locator("#emojiTiles .emojiTile").first.click()
    p.click("#emojiDone")
    expect(field).to_have_value("  별도 🎉" if auth else "  별도 👍🏽")
    p.click("#preview")
    expect(p.locator("#total")).to_have_text("2")
    if auth:
        expect(p.locator("#items .inTextEmoji")).to_have_count(2)
        p.reload(wait_until="networkidle")
        p.click("#edit")
        field.focus()
        expect(p.locator("#bubble")).to_have_text("별도 🎉")
        expect(p.locator("#bubble .inTextEmoji")).to_have_count(1)
        field.press("End")
        field.press("Backspace")
        expect(p.locator("#bubble")).to_have_text("별도")
        expect(p.locator("#bubble .inTextEmoji")).to_have_count(0)
        p.click("#preview")
        expect(p.locator("#items .inTextEmoji")).to_have_count(1)
    p.click("#edit")
    p.click("#empty")
    p.click("#yesBtn")
    expect(p.locator("#rcount")).to_have_text("0명")
    print("PASS emoji palette, selection, undo, personalization and per-row editing")


def workspace_tests(p):
    p.click("#paste")
    p.fill(
        "#pasteArea",
        "회사명\t이름\t직급\t전화번호\t그룹\t개별 문구\n다온\t김하늘\t과장\t01000000000\t시공사\t🎉\n하늘\t이바다\t부장\t01000000001\t설계사\t\n한강\t정나무\t차장\t01000000002\t시공사\t\n예시\t별이\t사원\t01000000004\t시공사\t",
    )
    p.click("#applyPaste")
    expect(p.locator("#rcount")).to_have_text("4명")
    template = "{회사명} {이름} {직급}님, 내일 뵙겠습니다."
    p.fill("#body", template)
    expect(p.locator("#bubble")).to_contain_text(
        "다온 김하늘 과장님, 내일 뵙겠습니다. 🎉"
    )
    mode = p.get_by_label("1행 방식", exact=True)
    mode.select_option("대체")
    expect(p.locator("#bubble")).to_have_text("🎉")
    mode.select_option("추가")
    p.click("#theme")
    expect(p.locator("html")).to_have_class(re.compile("dark"))
    expect(p.locator("#body")).to_have_value(template)
    p.click("#book")
    p.fill("#listName", "목록")
    p.click("#saveList")
    expect(p.locator("#myGroups")).to_contain_text("목록 · 4명")
    p.keyboard.press("Escape")
    p.click("#presets")
    p.fill("#templateName", "내일")
    p.click("#saveTemplate")
    expect(p.locator("#myTemplates")).to_contain_text("내일")
    p.keyboard.press("Escape")
    p.fill("#body", "")
    p.click("#presets")
    p.click("#myTemplates .pickSaved")
    expect(p.locator("#body")).to_have_value(template)
    p.locator("#mediaFile").set_input_files(
        {"name": "sample.txt", "mimeType": "text/plain", "buffer": b"abc"}
    )
    expect(p.locator("#fileSummary")).to_contain_text("sample.txt")
    expect(p.locator("#filePreview")).to_be_visible()
    expect(p.locator("#filePreview")).to_contain_text("sample.txt")
    p.click("#preview")
    expect(p.locator("#reviewNote")).to_contain_text("sample.txt")
    p.click("#testSend")
    expect(p.locator("#askText")).to_contain_text("내 텔레그램")
    p.click("#yesBtn")
    expect(p.locator("#toast")).to_contain_text("저장한 메시지로 보냈습니다")
    p.click("#lookup")
    p.click("#yesBtn")
    expect(p.locator("#good")).to_have_text("4")
    p.locator("#stop").wait_for(state="hidden")
    expect(p.locator("#sendLabel")).to_contain_text("3명")
    cbs = p.locator("#items input")
    expect(cbs.nth(3)).not_to_be_checked()
    cbs.nth(1).uncheck()
    p.reload(wait_until="networkidle")
    expect(p.locator("#sendLabel")).to_contain_text("2명")
    expect(cbs.nth(0)).to_be_checked()
    expect(cbs.nth(1)).not_to_be_checked()
    expect(cbs.nth(2)).to_be_checked()
    expect(cbs.nth(3)).not_to_be_checked()
    p.select_option("#groupFilter", "시공사")
    expect(p.locator("#items tr")).to_have_count(3)
    p.select_option("#groupFilter", "설계사")
    p.click("#send")
    expect(p.locator("#outsideWarning")).to_be_visible()
    p.check("#consent")
    expect(p.locator("#confirm")).to_be_disabled()
    p.check("#acceptOutside")
    expect(p.locator("#confirm")).to_be_enabled()
    p.click("#approval [data-close]")
    p.select_option("#groupFilter", "")
    cbs.nth(3).check()
    p.click("#send")
    expect(p.locator("#approvalFile")).to_contain_text("sample.txt")
    expect(p.locator("#nameWarning")).to_be_visible()
    p.check("#consent")
    expect(p.locator("#confirm")).to_be_disabled()
    p.check("#acceptNames")
    p.check("#scheduleOn")
    expect(p.locator("#scheduleAt")).to_be_visible()
    expect(p.locator("#confirm")).to_be_enabled()
    p.click("#confirm")
    expect(p.locator("#stop")).to_have_text("예약 취소")
    p.click("#stop")
    expect(p.locator("#title")).to_have_text("전송 결과")
    expect(p.locator("#sent")).to_have_text("0")
    p.click("#restart")
    p.click("#yesBtn")
    expect(p.locator("#title")).to_have_text("메시지 작성")
    p.click("#book")
    p.click("#myGroups .pickSaved")
    p.select_option("#selectTeam", "시공사")
    p.click("#loadTeam")
    expect(p.locator("#rcount")).to_have_text("3명")
    expect(p.get_by_label("1행 개별 문구", exact=True)).to_have_value("")
    p.click("#settings")
    p.check("#setPw")
    p.fill("#newPw", "temporary123")
    p.fill("#repeatPw", "temporary123")
    p.click("#savePrefs")
    p.click("#lockNow")
    expect(p.locator("#locked")).to_be_visible()
    p.keyboard.press("Escape")
    expect(p.locator("#locked")).to_be_visible()
    expect(p.locator("#compose")).to_be_hidden()
    p.fill("#unlockPw", "temporary123")
    p.click("#unlock")
    expect(p.locator("#rcount")).to_have_text("3명")
    expect(p.locator("#compose")).to_be_visible()
    print(
        "PASS saved lists, templates, dark theme, attachment, test delivery, reload, mismatch, schedule, lock"
    )


def scenario(browser, auth):
    svc, url = server(auth)
    try:
        url0 = url.split("#")[0]
        with httpx.Client(trust_env=False) as http:
            assert http.post(url0 + "api", json={"op": "state"}).status_code == 403
            assert http.get(url0 + "account.py").status_code == 404
            assert http.get(url0, headers={"Host": "other:80"}).status_code == 404
            assert (
                http.post(
                    url0 + "api",
                    headers={
                        "Origin": "http://example.com",
                        "X-One-Key": url.split("#")[1],
                    },
                    json={"op": "state"},
                ).status_code
                == 403
            )
        p = browser.new_page(locale="ko-KR")
        p.set_default_timeout(9500)
        errs = []
        p.on("pageerror", lambda err: errs.append(str(err)))
        p.goto(url, wait_until="networkidle")
        expect(p).to_have_title(re.compile("SendWing"))
        expect(p.locator("#rail .brand")).to_contain_text("SendWing")
        expect(p.locator("link[rel=icon]")).to_have_attribute("href", "/sendwing.svg")
        assert p.locator(".brand img, #sky img").evaluate_all(
            "(imgs) => imgs.length === 2 && imgs.every(i => i.complete && i.naturalWidth > 0)"
        )
        for width, height in [
            (320, 800),
            (390, 830),
            (915, 720),
            (981, 768),
            (1024, 768),
            (1280, 720),
            (1440, 900),
            (1920, 1080),
            (1366, 768),
        ]:
            p.set_viewport_size({"width": width, "height": height})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if width >= 981:
                assert p.evaluate(
                    """() => {
                        const box = id => document.getElementById(id).getBoundingClientRect();
                        return box('preview').bottom <= innerHeight &&
                            box('rail').right < box('compose').left &&
                            box('grid').width <= box('gridScroll').width + 1;
                    }"""
                ), (width, height)
        emoji_tests(p, auth)
        if not auth:
            grid_tests(p)
        p.click("#presets")
        p.locator("#samples button").first.click()
        expect(p.locator("#body")).to_have_value(re.compile("회의실"))
        p.click("#formatHelp")
        p.click("#formatDialog .wide")
        data = "이름,전화번호,개별 문구\n김하늘,010-0000-0000,\n이바다,010-0000-0001,이바다님 별도 안내\n정나무,010-0000-0002,\n한여름,010-0000-0003,\n김하늘,01000000000,\n영업팀,010-45,"
        p.locator("#file").set_input_files(
            {
                "name": "people.csv",
                "mimeType": "text/csv",
                "buffer": data.encode("utf-8-sig"),
            }
        )
        expect(p.get_by_label("1행 이름", exact=True)).to_have_value(
            re.compile("김하늘")
        )
        p.fill("#body", "{이름}님, 안녕하세요.\n내일 회의는 오전 10시에 시작합니다.")
        expect(p.locator("#bubble")).to_contain_text("김하늘님")
        p.click("#next")
        expect(p.locator("#bubble")).to_have_text("이바다님 별도 안내")
        expect(p.locator("#dupCount")).to_have_text("1")
        expect(p.locator("#badCount")).to_have_text("1")
        p.click("#toBad")
        expect(p.get_by_label("6행 전화번호", exact=True)).to_be_focused()
        p.click("#preview")
        p.wait_for_selector("#items tr")
        assert p.inner_text("#total") == "6"
        assert p.inner_text("#issues") == "1"
        p.click("#items tr:nth-child(2) button")
        assert p.inner_text("#dmsg") == "이바다님 별도 안내"
        p.click("#detail button.wide")
        p.click("#edit")
        expect(p.get_by_label("2행 개별 문구", exact=True)).to_have_value(
            "이바다님 별도 안내"
        )
        p.fill(
            "#body",
            "{이름}님, 안녕하세요.\n내일 회의는 오전 10시에 시작합니다.\n감사합니다.",
        )
        assert p.is_disabled("#step2")
        p.click("#preview")
        p.click("#lookup")
        if not auth:
            p.wait_for_selector("#authdialog[open]")
            p.click("#authdialog button.icon")
            assert p.is_hidden("#send")
            p.click("#edit")
            p.click("#empty")
            p.click("#yesBtn")
            p.click("#paste")
            p.fill("#pasteArea", "\n".join(f"0100000{i:04d}" for i in range(82)))
            p.click("#applyPaste")
            expect(p.locator("#rcount")).to_have_text("82명")
            p.click("#gridNext")
            expect(p.get_by_label("82행 전화번호", exact=True)).to_have_value(
                "01000000081"
            )
            p.click("#gridBack")
            p.fill("#body", "안녕하세요.")
            p.click("#preview")
            expect(p.locator("#total")).to_have_text("82")
            p.click("#pageNext")
            p.click("#pageNext")
            assert p.locator("#items tr").count() == 2
            p.fill("#search", "01000000001")
            assert p.locator("#items tr").count() == 1
        else:
            p.click("#yesBtn")
            expect(p.locator("#good")).to_have_text("3", timeout=11000)
            p.locator("#stop").wait_for(state="hidden")
            assert p.inner_text("#issues") == "2"
            p.fill("#search", "김하늘")
            expect(p.locator("#selected")).to_contain_text("보이지 않는 2명")
            p.click("#only")
            expect(p.locator("#sendLabel")).to_contain_text("1명")
            p.fill("#search", "")
            p.locator("#items input").nth(1).check()
            p.click("#send")
            assert p.is_disabled("#confirm")
            assert "2명" in p.inner_text("#count")
            assert "이바다님 별도 안내" in p.inner_text("#names")
            assert "정나무" not in p.inner_text("#names")
            p.check("#consent")
            p.click("#confirm")
            expect(p.locator("#title")).to_have_text("전송 결과", timeout=7000)
            assert p.inner_text("#sent") == "1"
            p.click("#issues")
            assert p.locator("#items tr").count() == 3
            p.select_option("#reason", "조회 불가")
            assert p.locator("#items tr").count() == 1
            assert "한여름" in p.inner_text("#items")
            assert p.is_hidden("#send")
            assert p.is_visible("#copy")
            with p.expect_download() as d:
                p.click("#save")
            wb = load_workbook(io.BytesIO(Path(d.value.path()).read_bytes()))
            assert wb.sheetnames == ["확인 필요", "전체 결과"]
            assert [c.value for c in wb.worksheets[1]["E"]] == [
                "상태",
                "전송 완료",
                "전송 실패",
                "선택 제외",
                "조회 불가",
                "중복 제외",
                "입력 오류",
            ]
            assert wb.worksheets[0].max_row == 4
            p.reload(wait_until="networkidle")
            expect(p.locator("#title")).to_have_text("전송 결과")
            p.click("#restart")
            p.click("#yesBtn")
            expect(p.get_by_label("1행 이름", exact=True)).to_have_value("")
            print("Downloaded Excel categories and result recovery verified")
            workspace_tests(p)
        assert not errs, errs
        p.click("#quit")
        p.click("#yesBtn")
        p.get_by_text("종료했습니다.", exact=False).wait_for()
        svc.wait(timeout=8)
        p.close()
        print("PASS browser -", ("mock connected" if auth else "offline"))
    finally:
        if svc.poll() is None:
            svc.terminate()
        svc.wait(timeout=10)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH"),
            headless=True,
            args=["--disable-gpu"],
        )
        for auth in (False, True):
            scenario(browser, auth)
        browser.close()
