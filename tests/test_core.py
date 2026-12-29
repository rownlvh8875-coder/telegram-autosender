import asyncio
import inspect
import io
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import account
from account import Account
from batch import Batch
from contacts import Notice, draft_preview, from_file, normalize, parse, report
from openpyxl import Workbook, load_workbook
from sample import FakeClient, fake_connected
from telethon import TelegramClient, errors, functions, types


def check(expr, desc):
    assert expr, desc
    print("PASS", desc)


def offline():
    assert (
        normalize("010-0000-0001")
        == normalize("1000000001")
        == normalize("+82 10 0000 0001")
        == "+821000000001"
    )
    check(
        not normalize("010-123")
        and not normalize("+82 010 1234 5678")
        and not normalize("010xyz"),
        "phone formatting and rejection",
    )
    data = '이름\t전화번호\t개별 문구\n김하늘\t010-0000-0000\t"안녕, {이름}님\n내일 뵐게요."\n이바다\t1000000001\t\n다른 이름\t+821000000000\t'
    rows = parse(data, "{이름} 안녕하세요.")
    d = draft_preview(data, "{이름} 안녕하세요.", 1)
    check(
        d["row"] == rows[1].public() and d["ready"] == 2 and d["repeated"] == 1,
        "draft matches final individual messages",
    )
    check(
        draft_preview(data, "", 90)["index"] == 2,
        "draft paging after shortening the list",
    )
    check(
        rows[0].body == "안녕, 김하늘님\n내일 뵐게요."
        and rows[1].body == "이바다 안녕하세요."
        and rows[2].state == "중복 제외",
        "Excel paste, multiline messages, duplicate numbers",
    )
    check(
        parse("01000000000", "{이름}님")[0].state == "입력 오류",
        "reject blank names in template",
    )
    check(
        parse("01000000000", "00" * 2050)[0].state == "입력 오류",
        "message length check",
    )
    check(
        parse("김하늘  010-0000-0000", "{이름}님")[0].body == "김하늘님",
        "space-separated name",
    )
    check(
        len(
            parse(
                from_file(
                    "이름,전화번호\r\n김하늘,01000000000\r\n".encode("cp949"), "csv"
                ),
                "ok",
            )
        )
        == 1,
        "Korean CSV",
    )
    wb = Workbook()
    ws = wb.active
    ws.append(["이름", "전화번호", "개별 문구"])
    ws.append(["김하늘", 1000000000, "후속\n안내"])
    ws.append(["이바다", "01000000001", None])
    stream = io.BytesIO()
    wb.save(stream)
    rows = parse(from_file(stream.getvalue(), "xlsx"), "공지")
    check(
        len(rows) == 2
        and rows[0].phone == "+821000000000"
        and rows[0].body == "후속\n안내"
        and rows[1].body == "공지",
        "Excel first sheet, leading zero and override",
    )
    rows[0].name = "=1+1"
    rows[0].profile = "=2+3"
    sheet = load_workbook(io.BytesIO(report(rows))).worksheets[1]
    check(
        sheet["B2"].data_type == "s"
        and sheet["D2"].data_type == "s"
        and sheet["C2"].value == "010-0000-0000",
        "Excel output stored as text",
    )
    check(
        "allow_paid_stars" in inspect.signature(TelegramClient.send_message).parameters,
        "packaged Telegram library parameters",
    )
    b = functions.contacts.ResolvePhoneRequest("+821000000000")
    check(isinstance(bytes(b), bytes), "Telegram phone request serialization")


async def task(digits):
    b = Batch()
    fake_connected(b)
    b.lookup_interval = 0.001
    b.send_interval = 0.001
    await b.command(
        "preview",
        {"text": "\n".join("0100000000" + str(i) for i in digits), "body": "안내"},
    )
    await b.command("lookup", {"tag": b.tag})
    await b.task
    return b


async def send(b):
    await b.command(
        "send",
        {
            "tag": b.tag,
            "confirm": True,
            "ids": [r.idx for r in b.rows if r.state == "전송 가능"],
        },
    )
    await b.task


async def rejected(b, op, data):
    try:
        await b.command(op, data)
    except Notice:
        return True
    return False


async def online_sim():
    b = await task([0, 1, 2, 3, 6, 9])
    cl = b.account.client
    check(
        not cl.sent
        and [r.state for r in b.rows]
        == ["전송 가능"] * 3 + ["조회 불가", "중복 제외", "조회 제외"],
        "lookup only, private/unavailable number, duplicate Telegram ID and bot exclusion",
    )
    check(
        await rejected(b, "send", {"tag": b.tag, "ids": [1]})
        and await rejected(b, "send", {"tag": b.tag, "ids": [5], "confirm": True})
        and await rejected(b, "send", {"tag": "wrong", "ids": [1], "confirm": True}),
        "reject stale, invalid or unconfirmed selection",
    )
    await send(b)
    check(
        [r.state for r in b.rows][:3] == ["전송 완료", "전송 실패", "전송 완료"]
        and len(cl.sent) == 3,
        "recipient failure isolated",
    )
    check(
        all(
            i[2]["allow_paid_stars"] is None
            and i[2]["allow_paid_floodskip"] is False
            and i[2]["parse_mode"] is None
            for i in cl.sent
        ),
        "no paid options, no hidden text formatting",
    )
    await b.command("preview", {"text": "01000000000", "body": "안내"})
    await b.command("lookup", {"tag": b.tag})
    await b.task
    check(
        b.rows[0].state == "기전송 제외",
        "same-account same-message replay prevented in process",
    )
    b = await task([4, 0])
    await send(b)
    check(
        [r.state for r in b.rows] == ["결과 불명", "미전송"]
        and len(b.account.client.sent) == 1,
        "connection dropped, no retry or further sends",
    )
    b = await task([5, 2])
    await send(b)
    check(
        [r.state for r in b.rows] == ["요청 제한", "미전송"]
        and b.wait_until > time.monotonic(),
        "stop on send flood wait",
    )
    b = await task([7, 0])
    check(
        len(b.account.client.calls) == 1
        and b.rows[0].state == "요청 제한"
        and await rejected(b, "lookup", {"tag": b.tag}),
        "stop on lookup flood wait",
    )
    b = await task([8, 0])
    check(
        b.restricted and len(b.account.client.calls) == 1, "stop on account restriction"
    )
    b = await task([0, 2])
    b.send_interval = 2
    await b.command("send", {"tag": b.tag, "ids": [1, 2], "confirm": True})
    await asyncio.sleep(0.05)
    await b.command("stop", {})
    await b.task
    check(
        len(b.account.client.sent) == 1 and b.rows[1].state == "미전송",
        "stop button prevents next message",
    )
    b = Batch()
    fake_connected(b)
    b.lookup_interval = 3.2
    await b.command("preview", {"text": "01000000000\n01000000001", "body": "공지"})
    await b.command("lookup", {"tag": b.tag})
    await b.task
    calls = b.account.client.calls
    check(calls[1][0] - calls[0][0] >= 3.0, "actual elapsed lookup interval >= 3s")
    b = Batch()
    await b.command("login", {"api_id": "bad", "api_hash": "bad"})
    await b.account.task
    check(
        b.account.auth == "off" and b.account.warning,
        "invalid credentials stay offline",
    )
    a = Account()
    a.path = None
    mock = FakeClient()
    mock.connect = AsyncMock()
    mock.qr_login = AsyncMock(
        return_value=SimpleNamespace(
            url="tg://login?token=test",
            wait=AsyncMock(side_effect=errors.SessionPasswordNeededError(None)),
        )
    )
    mock.sign_in = AsyncMock(
        return_value=types.User(id=1, first_name="테스트", phone="820000000000")
    )
    with patch.object(account, "TelegramClient", return_value=mock):
        await a.login({"api_id": "123456", "api_hash": "0" * 32})
        check(
            a.auth == "password" and a.qr is None,
            "mock QR followed by two-factor prompt",
        )
        await a.password("mock")
        check(a.me.id == 1 and a.auth == "on", "mock two-factor sign in")
        await a.cancel(True)
        check(not a.saved() and a.auth == "off", "logout")


if __name__ == "__main__":
    offline()
    asyncio.run(online_sim())
