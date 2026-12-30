"""Loopback-only web UI. Nothing is sent until explicitly requested."""

import asyncio
import base64
import json
import logging
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from batch import Batch
from contacts import (
    Notice,
    draft_preview,
    from_file,
    records_from_text,
    report,
    require,
)
from updater import Updater, sha
from vault import Vault, storage_root

HERE = Path(__file__).resolve().parent
STATIC = {
    "/sendwing.svg": ("sendwing.svg", "image/svg+xml"),
    "/airmail.svg": ("airmail.svg", "image/svg+xml"),
    "/horizon.svg": ("horizon.svg", "image/svg+xml"),
    "/sendwing.css": ("sendwing.css", "text/css; charset=utf-8"),
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/desk.js": ("desk.js", "text/javascript; charset=utf-8"),
    "/desk.css": ("desk.css", "text/css; charset=utf-8"),
    "/emojis.js": ("emojis.js", "text/javascript; charset=utf-8"),
    "/emoji-data.json": ("emoji-data.json", "application/json; charset=utf-8"),
    "/UNICODE.txt": ("UNICODE.txt", "text/plain; charset=utf-8"),
    "/grid.js": ("grid.js", "text/javascript; charset=utf-8"),
    "/updates.js": ("updates.js", "text/javascript; charset=utf-8"),
    "/ui.js": ("ui.js", "text/javascript; charset=utf-8"),
}
logging.disable(logging.CRITICAL)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *args):
        pass

    def answer(self, status, data=b"", mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path not in STATIC:
            return self.answer(404)
        f, mime = STATIC[self.path]
        self.answer(200, (HERE / f).read_bytes(), mime)

    def do_POST(self):
        s = self.server
        if (
            self.headers.get("Host") != s.host
            or self.headers.get("Origin") != "http://" + s.host
            or not secrets.compare_digest(
                self.headers.get("X-One-Key", "").encode(), s.token.encode()
            )
            or self.path != "/api"
            or self.headers.get_content_type() != "application/json"
        ):
            return self.answer(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            require(
                0 < n <= 8 * 1024 * 1024, "파일이 너무 큽니다. 5MB 이내로 불러오세요."
            )
            p = json.loads(self.rfile.read(n))
            result = asyncio.run_coroutine_threadsafe(s.handle_api(p), s.loop).result(
                timeout=65
            )
            self.answer(200, result)
        except Notice as e:
            self.answer(400, {"error": str(e)})
        except (ConnectionError, OSError):
            return
        except Exception as ex:
            self.answer(
                400,
                {
                    "error": "요청을 처리할 수 없습니다. 화면의 상태를 확인하세요. ("
                    + type(ex).__name__
                    + ")"
                },
            )


class Local(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, exe=None, root=None):
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.token = secrets.token_urlsafe(32)
        self.url = "http://" + self.host + "/#" + self.token
        self.loop = asyncio.get_running_loop()
        self.lock = asyncio.Lock()
        self.last = time.monotonic()
        self.quit = asyncio.Event()
        self.vault = Vault(root)
        self.app = Batch(self.vault)
        self.updater = Updater(exe)
        self.installing = False
        self.open_browser = True
        self.reopen = lambda: False

    def handle_error(self, request, client_address):
        pass

    async def handle_api(self, p):
        op = p.get("op")
        if op == "guard" or (op == "state" and self.vault.expired()):
            self.last = time.monotonic()
            return self.vault.status()
        if op == "unlock" or op == "lock" or op == "active":
            return self.vault.command(op, p)
        require(not self.vault.expired(), "잠금을 먼저 해제하세요.")
        if op in ("update_status", "update_check", "update_settings", "update_install"):
            require(
                not self.quit.is_set() and not self.installing,
                "업데이트를 적용하고 있습니다.",
            )
            require(
                op == "update_status" or not self.app.job,
                "조회·전송이 끝난 후 업데이트하세요.",
            )
            if op != "update_install":
                return await self.updater.command(op, p)
            require(
                self.app.account.auth in ("off", "on") and p.get("tag") == self.app.tag,
                "작업 상태가 바뀌었습니다. 다시 확인하세요.",
            )
            self.installing = True
            try:
                result = await self.updater.command(op, p)
                self.quit.set()
                return result
            finally:
                self.installing = False
        async with self.lock:
            require(
                not self.installing or op == "state", "업데이트를 적용하고 있습니다."
            )
            require(not self.quit.is_set(), "프로그램을 종료하는 중입니다.")
            self.last = time.monotonic()
            require(not self.vault.expired(), "잠금을 먼저 해제하세요.")
            if op in (
                "save_item",
                "delete_item",
                "load_item",
                "preferences",
                "erase_history",
            ):
                require(not self.app.job, "진행 중인 작업을 마친 뒤 변경하세요.")
                return self.vault.command(op, p)
            if op == "draft":
                return draft_preview(
                    p.get("text", ""),
                    p.get("body", ""),
                    int(p.get("index", 0)),
                    p.get("custom"),
                )
            if op == "paste":
                return {"cells": records_from_text(p["text"])}
            if op == "import":
                require(not self.app.job, "작업을 마친 후에 불러오세요.")
                info = {}
                return {
                    "cells": records_from_text(
                        from_file(
                            base64.b64decode(p["data"], validate=True), p["ext"], info
                        )
                    ),
                    **info,
                }
            if op == "report":
                require(
                    self.app.rows and not self.app.job,
                    "작업이 끝난 후에 결과표를 저장하세요.",
                )
                self.app.validate(p)
                return {"data": base64.b64encode(report(self.app.rows)).decode()}
            if op == "quit":
                require(not self.app.job, "진행 중인 작업을 중지한 뒤 종료하세요.")
                self.quit.set()
                return {}
            return await self.app.command(op, p)

    def launch_browser(self):
        self.last = time.monotonic()
        try:
            os.startfile(self.url)
        except OSError:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None,
                "브라우저 주소창에 다음 주소를 입력하세요. 다른 사람에게 공유하지 마세요.\n\n"
                + self.url,
                "SendWing",
                0x40,
            )

    async def run(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()
        if "--portable" not in sys.argv:
            print("\n  SendWing   |   텔레그램 개별 전송 도우미\n")
            print(
                "  사용 중 이 창을 열어 두세요. 전용 주소를 다른 사람과 공유하지 마세요."
            )
            print("  " + self.url + "\n", flush=True)
        try:
            if os.name == "nt" and self.open_browser:
                self.launch_browser()
            while not self.quit.is_set():
                await asyncio.sleep(0.5)
                if self.reopen():
                    self.launch_browser()
                if not self.vault.failed and time.time() >= self.vault.next_cleanup:
                    try:
                        self.vault.cleanup()
                    except Exception:
                        self.vault.next_cleanup = time.time() + 60
                if time.monotonic() - self.last > 130:
                    self.app.stop.set()
                    if not self.app.job:
                        self.quit.set()
        finally:
            self.app.stop.set()
            if self.app.task:
                await asyncio.gather(self.app.task, return_exceptions=True)
            await self.app.account.cancel()
            if self.app.account.warning:
                print(self.app.account.warning)
            await asyncio.to_thread(self.shutdown)
            self.server_close()
            print("  종료되었습니다.")


async def smoke_test():
    """Check the exact packaged runtime with synthetic data, on loopback only."""
    from http.client import HTTPConnection
    from io import BytesIO

    from openpyxl import load_workbook

    if os.name == "nt":
        from account import dpapi

        sample = secrets.token_bytes(32)
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            vault = Vault(Path(td))
            vault.command(
                "preferences", dict(idle=5, days=7, change=True, password=sample.hex())
            )
            vault.command(
                "save_item", dict(kind="templates", name="예시", value="공통 인사")
            )
            vault.record("offline")
            vault = Vault(Path(td))
            if not vault.expired():
                raise RuntimeError("Missing lock")
            vault.command("unlock", {"password": sample.hex()})
            if (
                not vault.seen("offline")
                or vault.data["templates"]["예시"] != "공통 인사"
            ):
                raise RuntimeError("Storage error")
        if dpapi(dpapi(sample), True) != sample:
            raise RuntimeError("DPAPI check failed")
    server = Local()
    server.open_browser = False
    server.app.account.path = None
    task = asyncio.create_task(server.run())

    def visit():
        h = HTTPConnection(server.host, timeout=12)
        try:
            for path in STATIC:
                h.request("GET", path)
                answer = h.getresponse()
                if answer.status != 200 or len(answer.read()) < 100:
                    raise RuntimeError("Missing application assets")

            def submit(op, **params):
                h.request(
                    "POST",
                    "/api",
                    json.dumps(dict(op=op, **params)),
                    headers={
                        "Content-Type": "application/json",
                        "Origin": "http://" + server.host,
                        "X-One-Key": server.token,
                    },
                )
                answer = h.getresponse()
                if answer.status != 200:
                    raise RuntimeError("Local API failed")
                return json.loads(answer.read())

            draft = submit(
                "draft",
                text=[["별", "01000000000", ""]],
                body="📢{이름}🎉",
                custom={"0": [[6, "🎉", "9007199254740993"]]},
            )
            if draft["row"]["custom"] != [[3, "🎉", "9007199254740993"]]:
                raise RuntimeError("Emoji offset mismatch")
            data = submit(
                "preview",
                text="예시\t01000000000\n예시\t01000000000\n오류\t010",
                body="{이름}님 안내입니다.",
            )
            if [r["state"] for r in data["rows"]] != [
                "조회 전",
                "중복 제외",
                "입력 오류",
            ] or data["rows"][0]["body"] != "예시님 안내입니다.":
                raise RuntimeError("Preview mismatch")
            result = submit("report", tag=data["tag"])
            wb = load_workbook(BytesIO(base64.b64decode(result["data"])))
            if (
                wb.sheetnames != ["확인 필요", "전체 결과"]
                or wb.worksheets[1].max_row != 4
            ):
                raise RuntimeError("Report mismatch")
            wb.close()
            submit("quit")
        finally:
            h.close()

    try:
        await asyncio.to_thread(visit)
    finally:
        server.quit.set()
        await task
    return 0


async def main():
    if "--self-test" in sys.argv:
        return await smoke_test()
    if os.name != "nt":
        await Local().run()
        return 0
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.argtypes = [
        ctypes.c_void_p,
        wintypes.BOOL,
        wintypes.BOOL,
        wintypes.LPCWSTR,
    ]
    kernel.CreateEventW.restype = wintypes.HANDLE
    kernel.SetEvent.argtypes = [wintypes.HANDLE]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    # A second double-click reopens the original page. No URL or token is persisted.
    # Keep the original event ID to prevent concurrent copies writing the same vault.
    event = kernel.CreateEventW(None, False, False, "Local\\OneByOne_KR_Open_v13")
    existed = ctypes.get_last_error() == 183
    if not event:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if existed:
            if not kernel.SetEvent(event):
                raise ctypes.WinError(ctypes.get_last_error())
            return 0
        exe = (
            Path(sys.argv[2])
            if len(sys.argv) == 3 and sys.argv[1] == "--portable"
            else None
        )
        server = Local(exe, root=storage_root())
        server.reopen = lambda: kernel.WaitForSingleObject(event, 0) == 0
        await server.run()
    finally:
        kernel.CloseHandle(event)
    if server.updater.relaunch:
        if sha(exe.read_bytes()) != server.updater.relaunch:
            raise RuntimeError("Updated executable changed")
        os.startfile(str(exe))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        pass
