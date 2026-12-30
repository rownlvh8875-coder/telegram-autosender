"""Explicit Windows updates. Only the pinned repository can supply a release."""

import asyncio
import hashlib
import json
import os
import re
import secrets
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from contacts import Notice, require

VERSION = "v2.1.0"
REPO = "rownlvh8875-coder/telegram-autosender"
API = f"https://api.github.com/repos/{REPO}/releases"
CDN = {
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
    "github-releases.githubusercontent.com",
}
LIMIT = 96 * 1024 * 1024


@dataclass(frozen=True)
class Release:
    tag: str
    asset: int
    size: int
    digest: str


def version(tag):
    require(
        isinstance(tag, str)
        and re.fullmatch(r"v(?:0|[1-9][0-9]{0,6})(?:\.(?:0|[1-9][0-9]{0,6})){2}", tag),
        "버전 형식을 확인할 수 없습니다. 릴리스 페이지를 확인하세요.",
    )
    return tuple(map(int, tag[1:].split(".")))


def release(data):
    require(
        isinstance(data, dict)
        and data.get("draft") is False
        and data.get("prerelease") is False,
        "정식 릴리스가 아닙니다.",
    )
    tag = data.get("tag_name")
    if version(tag) <= version(VERSION):
        return None
    items = [
        a
        for a in data["assets"]
        if a.get("name") == "SendWing.exe" and a.get("state") == "uploaded"
    ]
    require(len(items) == 1, "새 버전의 실행 파일이 아직 준비되지 않았습니다.")
    item = items[0]
    size, asset, digest = item.get("size"), item.get("id"), item.get("digest")
    require(
        type(size) is int
        and 0 < size <= LIMIT
        and type(asset) is int
        and asset > 0
        and isinstance(digest, str)
        and re.fullmatch("sha256:[0-9a-f]{64}", digest),
        "실행 파일 크기나 SHA-256 정보를 확인할 수 없습니다.",
    )
    return Release(tag, asset, size, digest[7:])


class ReleaseRedirect(HTTPRedirectHandler):
    # Only the binary download may redirect to GitHub's HTTPS asset hosts.
    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        require(
            req.get_header("Accept") == "application/octet-stream"
            and u.scheme == "https"
            and u.netloc in CDN
            and not u.fragment,
            "허용된 GitHub 다운로드 주소가 아닙니다.",
        )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(path, *, asset=False, limit=1024 * 1024):
    # Never use a URL from a browser request or the release description.
    req = Request(
        API + path,
        headers={
            "User-Agent": "SendWing-Windows/" + VERSION,
            "Accept": "application/octet-stream"
            if asset
            else "application/vnd.github+json",
        },
    )
    deadline = time.monotonic() + (36 if asset else 12)
    with build_opener(ReleaseRedirect()).open(req, timeout=9) as response:
        require(response.status == 200, "GitHub에서 릴리스를 가져오지 못했습니다.")
        body = bytearray()
        while True:
            require(time.monotonic() < deadline, "다운로드 시간이 초과되었습니다.")
            chunk = response.read1(128 * 1024)
            if not chunk:
                break
            body.extend(chunk)
            require(len(body) <= limit, "다운로드 크기가 일치하지 않습니다.")
        return bytes(body)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(data, info):
    require(
        len(data) == info.size and sha(data) == info.digest and data.startswith(b"MZ"),
        "파일 검증에 실패했습니다. 설치하지 않았습니다.",
    )
    # PE signature, x64 COFF header and PE32+ optional header.
    off = int.from_bytes(data[60:64], "little")
    require(
        off >= 64
        and data[off : off + 6] == b"PE\0\0\x64\x86"
        and data[off + 24 : off + 26] == b"\x0b\x02",
        "Windows 64비트 실행 파일이 아닙니다.",
    )


def swap(exe, original, data, info):
    verify(data, info)
    require(
        exe.is_file() and not exe.is_symlink() and sha(exe.read_bytes()) == original,
        "실행 파일이 변경되었습니다. 프로그램을 다시 시작하세요.",
    )
    backup = exe.with_name(
        exe.name + "." + VERSION + "-" + secrets.token_hex(4) + ".bak"
    )
    # Stage on the same volume, preserve the old image and never overwrite an
    # unrelated file. On Windows rename fails if the destination already exists.
    fd, name = tempfile.mkstemp(dir=exe.parent, prefix="SendWing-", suffix=".tmp")
    stage = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        verify(stage.read_bytes(), info)
        exe.rename(backup)
        try:
            stage.rename(exe)
        except OSError:
            try:
                backup.rename(exe)
            except OSError:
                raise Notice(
                    "원본 복원에 실패했습니다. 같은 폴더의 "
                    + backup.name
                    + " 파일을 확인하세요."
                ) from None
            raise
        return backup
    finally:
        stage.unlink(missing_ok=True)


class Updater:
    def __init__(self, exe=None):
        self.exe = exe
        self.original = sha(exe.read_bytes()) if exe else None
        self.disabled_file = (
            Path(os.environ["LOCALAPPDATA"]) / "OneByOneKR" / "updates.off"
            if os.name == "nt" and exe
            else None
        )
        self.offered = None
        self.running = False
        self.relaunch = None

    def status(self):
        return {
            "current": VERSION,
            "available": self.offered.tag if self.offered else "",
            "portable": bool(self.exe),
            "automatic": bool(self.disabled_file and not self.disabled_file.exists()),
        }

    async def command(self, op, p):
        if op == "update_status":
            return self.status()
        if op == "update_settings":
            require(
                self.disabled_file and type(p.get("auto")) is bool,
                "알림 설정은 Windows EXE에서 바꿀 수 있습니다.",
            )
            try:
                if p["auto"]:
                    self.disabled_file.unlink(missing_ok=True)
                else:
                    self.disabled_file.parent.mkdir(parents=True, exist_ok=True)
                    self.disabled_file.touch()
            except OSError:
                raise Notice("업데이트 설정을 저장할 수 없습니다.") from None
            return self.status()
        require(not self.running, "업데이트 작업 중입니다.")
        self.running = True
        try:
            if op == "update_check":
                self.offered = None
                self.offered = release(
                    json.loads(await asyncio.to_thread(get, "/latest"))
                )
            elif op == "update_install":
                info = self.offered
                require(
                    self.exe
                    and info
                    and p.get("confirm") is True
                    and p.get("version") == info.tag,
                    "최신 버전을 다시 확인한 후 설치하세요.",
                )
                data = await asyncio.to_thread(
                    get,
                    "/assets/" + str(info.asset),
                    asset=True,
                    limit=info.size,
                )
                try:
                    await asyncio.to_thread(swap, self.exe, self.original, data, info)
                except OSError:
                    raise Notice(
                        "파일을 교체할 수 없습니다. 개인 폴더에서 실행하거나 릴리스 페이지에서 직접 받으세요."
                    ) from None
                self.relaunch = info.digest
            else:
                raise Notice("지원하지 않는 업데이트 요청입니다.")
            return self.status()
        except Notice:
            raise
        except Exception:
            # Never expose credentials, signed asset links or exception text.
            raise Notice(
                "GitHub 연결에 실패했습니다. 네트워크를 확인하거나 잠시 후 다시 시도하세요."
            ) from None
        finally:
            self.running = False
