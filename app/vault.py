"""Local settings, explicitly saved content, and replay protection. No cloud sync."""

import hashlib
import json
import os
import secrets
import tempfile
import time
from pathlib import Path

from account import dpapi
from contacts import Notice, clean, grid_records, require


def storage_root():
    return Path(os.environ["LOCALAPPDATA"]) / "OneByOneKR" if os.name == "nt" else None


def verifier(password, salt):
    require(
        isinstance(password, str) and 1 <= len(password) <= 256,
        "앱 잠금 비밀번호를 확인하세요.",
    )
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 600000
    ).hex()


class Vault:
    def __init__(self, root=None):
        self.root = root
        self.data = {
            "groups": {},
            "templates": {},
            "password": None,
            "idle": 5,
            "mask": True,
            "days": 7,
            "dark": False,
        }
        self.history = {}
        self.failed = False
        self.last = time.monotonic()
        self.failures = 0
        self.throttle = 0
        self.next_cleanup = 0
        if root:
            try:
                for filename, target in [
                    ("workspace.dat", self.data),
                    ("history.dat", self.history),
                ]:
                    path = root / filename
                    if path.exists():
                        target.update(json.loads(dpapi(path.read_bytes(), True)))
                self.cleanup()
            except Exception:
                self.failed = True
        self.locked = bool(self.failed or self.data["password"])

    def write(self, filename, value):
        if self.root is None:
            return
        tmp = None
        try:
            raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
            require(
                len(raw) <= 16 * 1024 * 1024,
                "저장 공간이 부족합니다. 필요 없는 항목을 삭제하세요.",
            )
            data = dpapi(raw)
            self.root.mkdir(exist_ok=True, parents=True)
            with tempfile.NamedTemporaryFile(
                dir=self.root, delete=False, suffix=".new"
            ) as f:
                tmp = Path(f.name)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(self.root / filename)
        except Notice:
            raise
        except Exception:
            raise Notice(
                "암호화 저장에 실패했습니다. Windows 계정과 폴더 권한을 확인하세요."
            ) from None
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)

    def cleanup(self):
        now = time.time()
        days = self.data["days"]
        new = {k: v for k, v in self.history.items() if days and now - days * 86400 < v}
        if len(new) != len(self.history):
            self.write("history.dat", new)
            self.history = new
        self.next_cleanup = now + 600

    def seen(self, key):
        if self.next_cleanup <= time.time():
            self.cleanup()
        return bool(
            self.data["days"]
            and key in self.history
            and time.time() - self.history[key] < self.data["days"] * 86400
        )

    def record(self, key, remove=False):
        if not self.data["days"]:
            return
        new = self.history.copy()
        if remove:
            new.pop(key, None)
        else:
            new[key] = time.time()
        self.write("history.dat", new)
        self.history = new

    def expired(self):
        if (
            self.data["password"]
            and time.monotonic() - self.last >= self.data["idle"] * 60
        ):
            self.locked = True
        return self.locked

    def status(self):
        if self.expired():
            return {"locked": True, "failed": self.failed}
        return {
            "locked": False,
            "persistent": self.root is not None,
            "hasPassword": bool(self.data["password"]),
            "history": len(self.history),
            **{k: self.data[k] for k in ("idle", "mask", "days", "dark")},
            "groups": {k: len(v) for k, v in self.data["groups"].items()},
            "templates": list(self.data["templates"]),
        }

    def check(self, pw):
        require(
            not self.failed,
            "저장 정보를 열지 못했습니다. 원래 Windows 계정에서 실행하세요.",
        )
        require(time.monotonic() >= self.throttle, "잠시 후 다시 시도하세요.")
        entry = self.data["password"]
        if entry and not secrets.compare_digest(verifier(pw, entry[0]), entry[1]):
            self.failures += 1
            self.throttle = (
                time.monotonic() + min(60, 2 ** min(self.failures - 3, 6))
                if self.failures >= 3
                else 0
            )
            raise Notice("앱 잠금 비밀번호가 일치하지 않습니다.")
        self.failures = 0

    def command(self, op, p):
        if op == "unlock":
            self.check(p.get("password"))
            self.locked = False
        else:
            require(not self.expired(), "잠금을 먼저 해제하세요.")
        if op == "lock":
            require(
                self.data["password"], "설정에서 앱 잠금 비밀번호를 먼저 지정하세요."
            )
            self.locked = True
        elif op == "preferences":
            d = self.data.copy()
            require(
                p.get("idle") in (1, 5, 10, 30) and p.get("days") in (0, 1, 7, 30),
                "시간 설정을 확인하세요.",
            )
            d.update(
                idle=int(p["idle"]),
                days=int(p["days"]),
                dark=p.get("dark") is True,
                mask=p.get("mask") is True,
            )
            if p.get("change") is True:
                self.check(p.get("old"))
                password = p.get("password")
                if p.get("disable") is True:
                    d["password"] = None
                else:
                    require(
                        isinstance(password, str) and len(password.strip()) >= 8,
                        "비밀번호를 8자 이상 입력하세요.",
                    )
                    salt = secrets.token_hex(16)
                    d["password"] = [salt, verifier(password, salt)]
            self.write("workspace.dat", d)
            self.data = d
            self.cleanup()
        elif op == "erase_history":
            require(p.get("confirm") is True, "삭제 여부를 확인하세요.")
            self.write("history.dat", {})
            self.history = {}
        elif op in ("save_item", "load_item", "delete_item"):
            kind = p.get("kind")
            name = clean(p.get("name"))
            require(
                kind in ("templates", "groups")
                and 1 <= len(name) <= 52
                and "\n" not in name,
                "저장할 이름을 52자 이내로 입력하세요.",
            )
            items = self.data[kind].copy()
            if op == "load_item":
                require(name in items, "저장한 항목을 찾지 못했습니다.")
                return {"value": items[name]}
            if op == "delete_item":
                require(
                    name in items and p.get("confirm") is True,
                    "삭제할 항목을 확인하세요.",
                )
                del items[name]
            else:
                require(
                    name not in items or p.get("replace") is True,
                    "이미 있는 이름입니다. 덮어쓸지 확인하세요.",
                )
                if kind == "groups":
                    rows = grid_records(p.get("value"))
                    require(rows, "저장할 연락처가 없습니다.")
                    items[name] = [
                        [n, phone, "", co, job, group or name, ""]
                        for n, phone, _, co, job, group, _ in rows
                    ]
                else:
                    content = clean(p.get("value"))
                    require(
                        0 < len(content) <= 4096,
                        "저장할 문구를 4,096자 이내로 입력하세요.",
                    )
                    items[name] = content
                require(len(items) <= 200, "항목을 최대 200개까지 보관합니다.")
            updated = {**self.data, kind: items}
            self.write("workspace.dat", updated)
            self.data = updated
        self.last = time.monotonic()
        return self.status()
