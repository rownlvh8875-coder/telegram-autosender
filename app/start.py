"""Loopback-only web UI. Nothing is sent until explicitly requested."""

import asyncio
import base64
import json
import logging
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from batch import Batch
from contacts import Notice, draft_preview, from_file, report, require

HERE = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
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

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.token = secrets.token_urlsafe(32)
        self.url = "http://" + self.host + "/#" + self.token
        self.loop = asyncio.get_running_loop()
        self.lock = asyncio.Lock()
        self.last = time.monotonic()
        self.quit = asyncio.Event()
        self.app = Batch()
        self.open_browser = True

    def handle_error(self, request, client_address):
        pass

    async def handle_api(self, p):
        async with self.lock:
            require(not self.quit.is_set(), "프로그램을 종료하는 중입니다.")
            self.last = time.monotonic()
            op = p.get("op")
            if op == "draft":
                return draft_preview(
                    p.get("text", ""), p.get("body", ""), int(p.get("index", 0))
                )
            if op == "import":
                require(not self.app.job, "작업을 마친 후에 불러오세요.")
                return {
                    "text": from_file(
                        base64.b64decode(p["data"], validate=True), p["ext"]
                    )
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

    async def run(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()
        print("\n  한 명씩   |   텔레그램 개별 전송 도우미\n")
        print(
            "  이 창은 사용 중 열어 두세요. 브라우저가 열리지 않으면 아래 주소를 직접 여세요."
        )
        print("  전용 주소이므로 공유하지 마세요.\n\n  " + self.url + "\n", flush=True)
        try:
            if os.name == "nt" and self.open_browser:
                try:
                    os.startfile(self.url)
                except OSError:
                    pass
            while not self.quit.is_set():
                await asyncio.sleep(0.5)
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


async def main():
    if os.name == "nt":
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel.CreateMutexW.restype = ctypes.c_void_p
        guard = kernel.CreateMutexW(None, 0, "Local\\OneByOne_KR_v1")
        if not guard or ctypes.get_last_error() == 183:
            print("  이미 열린 프로그램 창을 확인하세요.")
            return 1
    await Local().run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        pass
