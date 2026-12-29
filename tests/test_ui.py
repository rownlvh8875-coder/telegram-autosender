"""Offline browser tests for the local app, including the packaged dependencies."""

import io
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
        for width, height in [(390, 830), (915, 720), (1440, 900), (1366, 768)]:
            p.set_viewport_size({"width": width, "height": height})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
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
        expect(p.locator("#list")).to_have_value(re.compile("김하늘"))
        p.fill("#body", "{이름}님, 안녕하세요.\n내일 회의는 오전 10시에 시작합니다.")
        expect(p.locator("#bubble")).to_contain_text("김하늘님")
        p.click("#next")
        expect(p.locator("#bubble")).to_have_text("이바다님 별도 안내")
        p.click("#preview")
        p.wait_for_selector("#items tr")
        assert p.inner_text("#total") == "6"
        assert p.inner_text("#issues") == "1"
        p.click("#items tr:nth-child(2) button")
        assert p.inner_text("#dmsg") == "이바다님 별도 안내"
        p.click("#detail button.wide")
        p.click("#edit")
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
            p.fill("#list", "\n".join(f"0100000{i:04d}" for i in range(82)))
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
            expect(p.locator("#list")).to_have_value("")
            print("Downloaded Excel categories and result recovery verified")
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
