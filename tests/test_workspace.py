"""Offline v2 coverage. The simulated Telegram client never opens a socket."""

import asyncio
import io
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from batch import Attachment, Batch
from contacts import Notice, from_file, parse
from openpyxl import Workbook
from sample import fake_connected
from start import Local
from vault import Vault


class DraftTests(unittest.TestCase):
    def test_visible_rows_and_named_columns(self):
        book = Workbook()
        sheet = book.active
        sheet.append(["회사명", "성명", "직급", "그룹", "연락처", "개별 문구", "방식"])
        for i in range(4):
            sheet.append(
                [
                    "테스트",
                    "이름" + str(i),
                    "과장",
                    "서울",
                    "0100000000" + str(i),
                    "🎉",
                    "자동",
                ]
            )
        sheet.row_dimensions[3].hidden = True
        sheet.row_dimensions[4].height = 7
        sheet["B3"] = "=2+2"
        content = io.BytesIO()
        book.save(content)
        # openpyxl omits a zero row height when serializing a workbook.
        fixture = io.BytesIO()
        with ZipFile(content) as src, ZipFile(fixture, "w") as dest:
            for name in src.namelist():
                data = src.read(name)
                if name == "xl/worksheets/sheet1.xml":
                    data = data.replace(b'ht="7"', b'ht="0"')
                dest.writestr(name, data)
        info = {}
        rows = parse(
            from_file(fixture.getvalue(), "xlsx", info),
            "{그룹} {회사명} {이름} {직급}님",
        )
        self.assertEqual(info["hidden"], 2)
        self.assertEqual([r.name for r in rows], ["이름0", "이름3"])
        self.assertEqual(rows[0].body, "서울 테스트 이름0 과장님 🎉")

    def test_overrides_custom_emoji_and_missing(self):
        rows = parse(
            [
                ["별", "01000000000", "🎉"],
                ["봄", "01000000001", "연락", "A", "", "", "추가"],
                ["봄", "01000000002", "🎉", "", "", "", "대체"],
                ["진", "01000000003", "1️⃣"],
            ],
            "📌{이름}",
            custom={"1": [[0, "🎉", "991"]]},
        )
        self.assertEqual(
            [r.body for r in rows], ["📌별 🎉", "📌봄 연락", "🎉", "📌진 1️⃣"]
        )
        self.assertEqual(rows[0].custom, [[4, "🎉", "991"]])
        self.assertEqual(parse("01000000001", "{회사명}")[0].state, "입력 오류")
        self.assertEqual(
            parse("이름\t전화번호\t개별 문구\n봄\t01000000001\t인사", "공통")[0].body,
            "인사",
        )
        self.assertRaises(
            Notice, parse, "전화번호\t전화번호\n01000000001\t01000000002", "인사"
        )

    def test_attachment_restrictions(self):
        for name, data in [
            ("x.exe", "YQ=="),
            ("a/x.txt", "YQ=="),
            ("x.pdf", "-"),
            ("a.txt", ""),
        ]:
            self.assertRaises(Notice, Attachment, dict(name=name, data=data))


class PrivateTests(unittest.TestCase):
    def test_encrypted_restart_retention_and_lock(self):
        # Stand-in for the OS credential store. Real DPAPI runs on the Windows runner.
        opaque = {}

        def adapter(data, decode=False):
            if decode:
                return opaque[data]
            idx = str(len(opaque)).encode()
            opaque[idx] = data
            return idx

        with tempfile.TemporaryDirectory() as temp, patch("vault.dpapi", adapter):
            root = Path(temp)
            db = Vault(root)
            db.command(
                "preferences",
                dict(idle=1, days=1, change=True, password="temporary-123"),
            )
            db.command(
                "save_item",
                dict(
                    kind="groups", name="서울", value=[["별", "01000000000", "일회용"]]
                ),
            )
            db.command(
                "save_item", dict(kind="templates", name="문구", value="안녕하세요")
            )
            db.record("receipt")
            self.assertNotIn(b"01000000000", (root / "workspace.dat").read_bytes())
            fresh = Vault(root)
            self.assertEqual(fresh.status(), {"locked": True, "failed": False})
            self.assertRaises(
                Notice, fresh.command, "load_item", dict(name="문구", kind="templates")
            )
            self.assertRaises(Notice, fresh.command, "unlock", {"password": "wrong"})
            fresh.command("unlock", {"password": "temporary-123"})
            self.assertEqual(
                fresh.command("load_item", dict(kind="groups", name="서울"))["value"][
                    0
                ],
                ["별", "01000000000", "", "", "", "서울", ""],
            )
            self.assertTrue(fresh.seen("receipt"))
            with patch("vault.time.time", return_value=time.time() + 86401):
                self.assertFalse(fresh.seen("receipt"))
                self.assertEqual(Vault(root).history, {})
            fresh.last -= 61
            self.assertTrue(fresh.expired())
            (root / "history.dat").write_bytes(b"invalid")
            broken = Vault(root)
            self.assertTrue(broken.status()["failed"])
            self.assertRaises(
                Notice, broken.command, "unlock", {"password": "temporary-123"}
            )


class DeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def prepare(self, vault=None):
        b = Batch(vault)
        b.account.path = None
        fake_connected(b)
        b.send_interval = b.lookup_interval = 0
        file = {"name": "sample.txt", "data": "YWJj"}
        await b.command(
            "preview", dict(text="가명\t01000000000", body="공통", attachment=file)
        )
        await b.command("lookup", dict(tag=b.tag))
        await b.task
        return b

    @staticmethod
    def request(b, **kwargs):
        return dict(tag=b.tag, ids=[1], confirm=True, acceptNames=True, **kwargs)

    async def test_locked_service(self):
        service = Local()
        try:
            await service.handle_api(
                dict(
                    op="preferences",
                    idle=1,
                    days=7,
                    change=True,
                    password="temporary-123",
                )
            )
            await service.handle_api(dict(op="lock"))
            self.assertEqual(
                await service.handle_api(dict(op="state")),
                {"locked": True, "failed": False},
            )
            for op in (
                "report",
                "lookup",
                "draft",
                "active",
                "preview",
                "send",
                "save_item",
                "update_install",
            ):
                with self.assertRaises(Notice):
                    await service.handle_api({"op": op})
        finally:
            service.server_close()

    async def test_self_mismatch_and_repeat(self):
        b = await self.prepare()
        self.assertTrue(b.rows[0].mismatch)
        await b.command("test_send", dict(tag=b.tag, id=1, confirm=True))
        self.assertFalse(b.attempts)
        with self.assertRaises(Notice):
            await b.command("send", dict(tag=b.tag, ids=[1], confirm=True))
        await b.command("send", self.request(b))
        await b.task
        self.assertEqual([m[0] for m in b.account.client.sent], ["self", 10])
        for _, body, options in b.account.client.sent:
            self.assertTrue(options["force_document"])
            self.assertEqual(options["file"].read(), b"abc")
            self.assertEqual(options["file"].name, "sample.txt")
            self.assertEqual(body, "공통")
        self.assertEqual((await self.prepare(b.vault)).rows[0].state, "기전송 제외")
        with self.assertRaises(Notice):
            await b.command(
                "preview",
                dict(
                    text="01000000000",
                    body="a" * 1025,
                    attachment=b.attachment.public(),
                ),
            )

    async def test_cancel_late_and_invalid(self):
        b = await self.prepare()
        now = int(time.time())
        for t in [now - 2, now + 8 * 86400, "tomorrow"]:
            with self.assertRaises(Notice):
                await b.command("send", self.request(b, scheduled=t))
        await b.command("send", self.request(b, scheduled=now + 60))
        await asyncio.sleep(0.01)
        await b.command("stop", {})
        await b.task
        self.assertFalse(b.account.client.sent)
        self.assertEqual(b.rows[0].state, "미전송")
        b = await self.prepare()
        await b.command("send", self.request(b, scheduled=now + 60))
        with patch("batch.time.time", return_value=now + 121):
            await b.task
        self.assertFalse(b.account.client.sent)
        self.assertIn("1분", b.progress)

    async def test_scheduled_target(self):
        b = await self.prepare()
        when = int(time.time()) + 60
        await b.command("send", self.request(b, scheduled=when))
        self.assertFalse(b.account.client.sent)
        with patch("batch.time.time", return_value=when):
            await b.task
        self.assertEqual(len(b.account.client.sent), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
