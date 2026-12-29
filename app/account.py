"""Telegram connection and opt-in Windows credential storage."""

import asyncio
import ctypes
import json
import os
import re
from pathlib import Path

import qrcode
from contacts import Notice, clean, require
from telethon import TelegramClient, errors
from telethon.sessions import StringSession


def dpapi(data, decrypt=False):
    from ctypes import wintypes as wt

    class Blob(ctypes.Structure):
        _fields_ = [("size", wt.DWORD), ("buffer", ctypes.c_void_p)]

    raw = ctypes.create_string_buffer(data)
    before = Blob(len(data), ctypes.addressof(raw))
    after = Blob()
    lib = ctypes.WinDLL("crypt32", use_last_error=True)
    f = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    f.argtypes = [
        ctypes.POINTER(Blob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wt.DWORD,
        ctypes.POINTER(Blob),
    ]
    f.restype = wt.BOOL
    free = ctypes.WinDLL("kernel32").LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    if not f(ctypes.byref(before), None, None, None, None, 1, ctypes.byref(after)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(after.buffer, after.size)
    finally:
        free(after.buffer)


def account_name(user):
    return clean(" ".join(x for x in [user.first_name, user.last_name] if x))[:120] or (
        "@" + user.username if user.username else "표시 이름 없음"
    )


class Account:
    def __init__(self):
        self.path = (
            Path(os.environ["LOCALAPPDATA"]) / "OneByOneKR" / "account.dat"
            if os.name == "nt"
            else None
        )
        self.client = None
        self.me = None
        self.auth = "off"
        self.qr = None
        self.remember = False
        self.warning = ""
        self.task = None
        self.phase = ""

    def saved(self):
        return bool(self.path and self.path.exists())

    def forget(self):
        if self.path:
            self.path.unlink(missing_ok=True)
        self.remember = False

    def status(self):
        return {
            "auth": self.auth,
            "phase": self.phase,
            "who": account_name(self.me)
            + "  ·  "
            + ("끝번호 " + self.me.phone[-4:] if self.me.phone else "연결됨")
            if self.me
            else "",
            "qr": self.qr,
            "saved": self.saved(),
            "warning": self.warning,
        }

    async def close(self, logout=False):
        cl = self.client
        self.client = self.me = self.qr = None
        self.auth = "off"
        self.phase = ""
        if cl:
            if logout and cl.is_connected():
                try:
                    if not await asyncio.wait_for(cl.log_out(), 8):
                        raise RuntimeError
                except Exception:
                    self.warning = "원격 로그아웃을 확인할 수 없습니다. 휴대폰의 설정 → 기기에서 이 연결을 종료하세요."
            try:
                await asyncio.wait_for(cl.disconnect(), 5)
            except Exception:
                pass

    def connected(self, me):
        require(me and not me.bot, "개인 계정으로 연결하세요.")
        self.me = me
        self.qr = None
        self.auth = "on"
        self.phase = ""
        if self.remember:
            try:
                info = [
                    self.client.api_id,
                    self.client.api_hash,
                    self.client.session.save(),
                ]
                data = dpapi(json.dumps(info).encode())
                self.path.parent.mkdir(exist_ok=True, parents=True)
                temp = self.path.with_suffix(".new")
                temp.write_bytes(data)
                temp.replace(self.path)
            except Exception:
                self.remember = False
                self.warning = (
                    "Windows에 로그인을 저장하지 못했습니다. 이번에만 연결합니다."
                )

    async def login(self, params):
        self.warning = ""
        try:
            resume = params.get("resume") is True
            if resume:
                require(self.saved(), "이 PC에 저장한 연결이 없습니다.")
                try:
                    api_id, api_hash, session = json.loads(
                        dpapi(self.path.read_bytes(), True)
                    )
                except Exception:
                    raise Notice(
                        "저장된 연결을 열 수 없습니다. 저장 정보 삭제 후 다시 연결하세요."
                    )
                self.remember = True
            else:
                require(
                    not self.saved(),
                    "다른 계정은 기존 저장 정보를 삭제한 후 연결하세요.",
                )
                api_id = str(params.get("api_id", "")).strip()
                api_hash = str(params.get("api_hash", "")).strip()
                require(
                    re.fullmatch(r"[1-9][0-9]{0,9}", api_id)
                    and int(api_id) < 2**31
                    and re.fullmatch("[a-fA-F0-9]{32}", api_hash),
                    "API ID는 숫자, API Hash는 영문과 숫자로 구성된 32자리입니다.",
                )
                self.remember = bool(self.path and params.get("remember") is True)
                session = ""
            cl = self.client = TelegramClient(
                StringSession(session),
                int(api_id),
                api_hash,
                device_model="One by One · PC",
                app_version="2.0.0",
                lang_code="ko",
                system_lang_code="ko",
                request_retries=0,
                connection_retries=1,
                flood_sleep_threshold=0,
                raise_last_call_error=True,
            )
            self.phase = "텔레그램 서버 연결"
            await asyncio.wait_for(cl.connect(), 28)
            if resume:
                self.phase = "저장한 계정 확인"
                me = await asyncio.wait_for(cl.get_me(), 18)
                require(
                    me,
                    "저장된 로그인이 만료되었습니다. 저장 정보 삭제 후 다시 연결하세요.",
                )
            else:
                for _ in range(4):
                    self.phase = "로그인 QR 발급"
                    qr = await asyncio.wait_for(cl.qr_login(), 20)
                    code = qrcode.QRCode(border=4)
                    code.add_data(qr.url)
                    self.qr = code.get_matrix()
                    self.auth = "qr"
                    self.phase = "휴대폰 승인"
                    try:
                        me = await qr.wait()
                        break
                    except TimeoutError:
                        self.qr = None
                        self.auth = "connecting"
                else:
                    raise Notice("QR 유효 시간이 지났습니다. 다시 연결하세요.")
            self.connected(me)
        except errors.SessionPasswordNeededError:
            self.auth = "password"
            self.qr = None
        except Exception as ex:
            self.warning = login_error(ex, self.phase)
            await self.close()

    async def password(self, pw):
        self.phase = "2단계 인증"
        try:
            user = await asyncio.wait_for(self.client.sign_in(password=pw), 30)
            self.warning = ""
            self.connected(user)
        except errors.PasswordHashInvalidError:
            self.auth = "password"
            self.warning = "2단계 인증 비밀번호를 확인하세요."
        except Exception as ex:
            self.warning = login_error(ex, self.phase)
            await self.close()

    async def cancel(self, forget=False):
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self.warning = ""
        if forget:
            self.forget()
        await self.close(logout=bool(self.me and (forget or not self.remember)))


def login_error(ex, phase=""):
    if isinstance(ex, Notice):
        return str(ex)
    if isinstance(ex, errors.ApiIdInvalidError):
        return "API ID와 API Hash를 다시 확인하세요."
    if isinstance(ex, errors.FloodError):
        return f"텔레그램 로그인 제한입니다. {getattr(ex, 'seconds', '지정된 ')}초 후 다시 시도하세요."
    if isinstance(ex, (TimeoutError, OSError)):
        reason = (
            "응답 시간 초과"
            if isinstance(ex, TimeoutError)
            else "접속 거부"
            if isinstance(ex, ConnectionRefusedError)
            else "통신 실패"
        )
        code = getattr(ex, "winerror", None)
        return (
            f"{phase or '연결 준비'} · {reason}"
            + (f" (Windows {code})" if type(code) is int else "")
            + ". 네트워크 상태와 사내 사용 허용 여부를 확인하세요. 이 오류로 API 정보가 틀렸는지는 판단할 수 없습니다."
        )
    return (
        "연결 실패 ("
        + type(ex).__name__
        + "). API 정보와 연결 상태를 확인하세요. 저장된 연결이 만료됐다면 삭제 후 다시 연결하세요."
    )
