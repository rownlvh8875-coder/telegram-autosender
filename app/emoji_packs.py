"""Account-scoped inline Telegram emoji. No external sticker or CDN URLs."""

import asyncio
import base64
from collections import OrderedDict

from contacts import Notice, require
from telethon import errors, functions, types

PAGE_SIZE = 18
FLOODS = (errors.FloodError, errors.PeerFloodError)


class EmojiShelf:
    def __init__(self):
        self.owner = None
        self.packs = {}
        self.documents = {}
        self.pack = None
        self.items = []
        self.images = OrderedDict()

    def verify(self, account, rows):
        for row in rows:
            for _, alt, key in row.custom:
                require(
                    account.auth == "on"
                    and account.me.id == self.owner
                    and self.documents.get(key) == alt,
                    "계정에서 사용할 수 없는 커스텀 이모티콘입니다. 이모티콘을 다시 선택하세요.",
                )

    async def request(self, batch, op, p):
        batch.allowed()
        a = batch.account
        if self.owner != a.me.id:
            self.__init__()
            self.owner = a.me.id
        try:
            if op == "emoji_packs":
                result = await asyncio.wait_for(
                    a.client(functions.messages.GetEmojiStickersRequest(hash=0)), 12
                )
                self.packs = {
                    str(pack.id): pack for pack in result.sets if not pack.archived
                }
                self.pack = None
                self.items = []
                return {
                    "packs": [[key, pack.title] for key, pack in self.packs.items()]
                }
            key = p.get("pack")
            page = p.get("page", 0)
            require(
                isinstance(key, str)
                and key in self.packs
                and type(page) is int
                and page >= 0,
                "팩을 다시 선택하세요.",
            )
            if self.pack != key:
                pack = self.packs[key]
                result = await asyncio.wait_for(
                    a.client(
                        functions.messages.GetStickerSetRequest(
                            stickerset=types.InputStickerSetID(
                                pack.id, pack.access_hash
                            ),
                            hash=0,
                        )
                    ),
                    12,
                )
                self.items = []
                for doc in result.documents:
                    attr = next(
                        (
                            t
                            for t in getattr(doc, "attributes", ())
                            if isinstance(t, types.DocumentAttributeCustomEmoji)
                        ),
                        None,
                    )
                    if attr and attr.alt and len(attr.alt) <= 32:
                        self.items.append((doc, attr))
                self.pack = key
            start = page * PAGE_SIZE
            require(start < max(len(self.items), 1), "페이지를 다시 선택하세요.")
            items = self.items[start : start + PAGE_SIZE]
            response = []
            for doc, attr in items:
                enabled = bool(attr.free or a.me.premium)
                if enabled:
                    self.documents[str(doc.id)] = attr.alt
                response.append(
                    {"id": str(doc.id), "alt": attr.alt, "enabled": enabled}
                )

            # Only thumbnails from the selected page, never entire animated/video packs.
            async def load():
                for index, (doc, _) in enumerate(items):
                    response[index]["image"] = await self.thumbnail(a.client, doc)

            try:
                await asyncio.wait_for(load(), 6)
            except TimeoutError:
                pass  # Each tile still has Telegram's own alternative emoji.
            return {
                "items": response,
                "pages": max(1, (len(self.items) + PAGE_SIZE - 1) // PAGE_SIZE),
            }
        except FLOODS as exc:
            raise Notice(batch.limit(exc)) from None
        except Notice:
            raise
        except Exception:
            raise Notice(
                "텔레그램 이모티콘을 가져오지 못했습니다. 계정 연결과 네트워크를 확인하세요."
            ) from None

    async def thumbnail(self, client, doc):
        if doc.id in self.images:
            return self.images[doc.id]
        limit = 48 * 1024
        thumb = next(
            (
                s
                for s in doc.thumbs or []
                if isinstance(s, types.PhotoCachedSize) and len(s.bytes) <= limit
            ),
            None,
        )
        if thumb:
            data = thumb.bytes
        else:
            thumb = next(
                (
                    s
                    for s in doc.thumbs or []
                    if isinstance(s, types.PhotoSize) and 0 < s.size <= limit
                ),
                None,
            )
            if not thumb and not (
                doc.mime_type == "image/webp" and 0 < doc.size <= limit
            ):
                return ""
            try:
                data = await client.download_media(doc, file=bytes, thumb=thumb)
            except FLOODS:
                raise
            except Exception:
                return ""
        if not data or len(data) > limit:
            return ""
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            mime = "webp"
        elif data.startswith(b"\xff\xd8\xff"):
            mime = "jpeg"
        elif data.startswith(b"\x89PNG\r\n\x1a\n"):
            mime = "png"
        else:
            return ""
        image = (
            "data:image/" + mime + ";base64," + base64.b64encode(data).decode("ascii")
        )
        self.images[doc.id] = image
        if len(self.images) > 96:
            self.images.popitem(last=False)
        return image


def entities(row):
    return [
        types.MessageEntityCustomEmoji(
            offset, len(alt.encode("utf-16-le")) // 2, int(key)
        )
        for offset, alt, key in row.custom
    ]
