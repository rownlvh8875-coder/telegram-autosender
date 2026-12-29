"""Exercise formatting and mock packs without opening a Telegram session."""

import inspect
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from batch import Batch
from contacts import Notice, draft_preview, parse
from emoji_packs import entities
from sample import fake_connected
from telethon import TelegramClient, errors, types

FREE = "9007199254740993"
PAID = "9007199254740994"


class EmojiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.b = Batch()
        fake_connected(self.b)
        self.b.account.path = None

    async def page(self):
        self.assertEqual(
            await self.b.command("emoji_packs", {}), {"packs": [["710", "테스트 팩"]]}
        )
        return await self.b.command("emoji_page", {"pack": "710"})

    def test_personalized(self):
        body = "📣{이름}님 🎉\n{이름}❤️"
        data = [
            ["김", "01000000000", ""],
            ["이하늘", "01000000002", ""],
            ["김", "01000000003", "별도 🎉"],
        ]
        marks = {"0": [[8, "🎉", FREE], [15, "❤️", PAID]], "3": [[3, "🎉", FREE]]}
        rows = parse(data, body, custom=marks)
        self.assertEqual(
            [[e.offset for e in entities(r)] for r in rows], [[5, 9], [7, 13], [3]]
        )
        self.assertEqual(draft_preview(data, body, 1, marks)["row"], rows[1].public())
        self.assertEqual(rows[1].body, "📣이하늘님 🎉\n이하늘❤️")
        self.assertEqual(entities(rows[0])[1].length, 2)

    def test_invalid_span(self):
        for spans in (
            [[1, "🎉", FREE]],
            [[0, "❤️", FREE]],
            [[0, "🎉", FREE]] * 2,
            [[0, "🎉", int(FREE)]],
        ):
            with self.assertRaises(Notice):
                parse("01000000000", "🎉", custom={"0": spans})

    async def test_permissions(self):
        page = await self.page()
        self.assertEqual([x["enabled"] for x in page["items"]], [True, False])
        payload = dict(text="01000000000", body="❤️", custom={"0": [[0, "❤️", PAID]]})
        with self.assertRaises(Notice):
            await self.b.command("preview", payload)
        self.b.account.me.premium = True
        self.assertTrue((await self.page())["items"][1]["enabled"])
        await self.b.command("preview", payload)
        self.b.account.me.id = 29
        with self.assertRaises(Notice):
            await self.b.command("lookup", dict(tag=self.b.tag))
        self.assertEqual(self.b.account.client.calls, [])

    async def test_inline_send(self):
        self.assertIn(
            "formatting_entities",
            inspect.signature(TelegramClient.send_message).parameters,
        )
        page = await self.page()
        item = page["items"][0]
        self.assertEqual(item["id"], FREE)
        self.assertEqual(item["image"], "")
        payload = dict(
            text=[["하늘", "01000000000", ""], ["별", "01000000002", "일반 👍"]],
            body="📌{이름}🎉",
            custom={"0": [[6, "🎉", FREE]]},
        )
        await self.b.command("preview", payload)
        self.assertEqual(
            (await self.b.command("state", {}))["custom"], payload["custom"]
        )
        await self.b.command("lookup", {"tag": self.b.tag})
        await self.b.task
        self.assertFalse(self.b.account.client.sent)
        await self.b.command(
            "send",
            {"tag": self.b.tag, "ids": [1, 2], "confirm": True, "acceptNames": True},
        )
        await self.b.task
        first, second = self.b.account.client.sent
        self.assertEqual(first[1], "📌하늘🎉")
        self.assertEqual(
            first[2]["formatting_entities"],
            [types.MessageEntityCustomEmoji(4, 2, int(FREE))],
        )
        self.assertEqual(second[2]["formatting_entities"], [])
        self.assertEqual(second[1], "일반 👍")

    async def test_pack_limits(self):
        await self.page()
        for p in [
            {"pack": "711"},
            {"pack": "710", "page": -1},
            {"pack": "710", "page": 2},
        ]:
            with self.assertRaises(Notice):
                await self.b.command("emoji_page", p)
        self.b.account.client = AsyncMock(side_effect=errors.FloodWaitError(None, 90))
        with self.assertRaises(Notice):
            await self.b.command("emoji_packs", {})
        with self.assertRaises(Notice):
            self.b.allowed()
        self.b.account.client.assert_awaited_once()

    async def test_thumbnails(self):
        doc = SimpleNamespace(thumbs=[types.PhotoSize("m", 40, 40, 17)], id=321)
        client = SimpleNamespace(
            download_media=AsyncMock(return_value=b"RIFF0000WEBPbytes")
        )
        for _ in range(2):
            self.assertTrue(
                (await self.b.shelf.thumbnail(client, doc)).startswith(
                    "data:image/webp;base64,"
                )
            )
        client.download_media.assert_awaited_once_with(
            doc, file=bytes, thumb=doc.thumbs[0]
        )
        doc.id = 322
        client.download_media.return_value = b"<svg/>"
        self.assertEqual(await self.b.shelf.thumbnail(client, doc), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
