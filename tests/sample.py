import asyncio
import sys
import time
from types import SimpleNamespace

from start import Local
from telethon import errors, functions, types


class FakeClient:
    def __init__(self):
        self.sent = []
        self.calls = []

    async def __call__(self, req):
        if isinstance(req, functions.messages.GetEmojiStickersRequest):
            return SimpleNamespace(
                sets=[
                    types.StickerSet(710, 12, "테스트 팩", "sample", 2, 1, emojis=True),
                    types.StickerSet(
                        711, 13, "보관함", "old", 1, 2, archived=True, emojis=True
                    ),
                ]
            )
        if isinstance(req, functions.messages.GetStickerSetRequest):
            assert (req.stickerset.id, req.stickerset.access_hash) == (710, 12)
            return SimpleNamespace(
                documents=[
                    types.Document(
                        9007199254740993 + i,
                        23,
                        b"",
                        None,
                        "application/x-tgsticker",
                        12345,
                        2,
                        [
                            types.DocumentAttributeCustomEmoji(
                                cp, req.stickerset, free=i == 0
                            )
                        ],
                    )
                    for i, cp in enumerate(["🎉", "❤️"])
                ]
            )
        self.calls.append((time.monotonic(), req.phone))
        digit = int(req.phone[-1])
        if digit == 3:
            raise errors.PhoneNotOccupiedError(req)
        if digit == 7:
            raise errors.FloodWaitError(req, 90)
        if digit == 8:
            raise errors.PeerFloodError(req)
        uid = 10 + (1 if digit == 6 else digit)
        user = types.User(
            id=uid,
            first_name=[
                "김하늘",
                "이바다",
                "정나무",
                "박고래",
                "강수진",
                "유별",
                "이바다",
                "안나",
                "송이",
                "우리",
            ][digit],
            access_hash=3600,
            bot=digit == 9,
        )
        return types.contacts.ResolvedPeer(types.PeerUser(uid), [], [user])

    async def send_message(self, peer, body, **kwargs):
        if isinstance(peer, types.InputPeerSelf):
            self.sent.append(("self", body, kwargs))
            return SimpleNamespace(id=124)
        self.sent.append((peer.user_id, body, kwargs))
        if peer.user_id == 11:
            raise errors.UserPrivacyRestrictedError(None)
        if peer.user_id == 14:
            raise TimeoutError
        if peer.user_id == 15:
            raise errors.FloodWaitError(None, 100)
        return SimpleNamespace(id=123)

    def is_connected(self):
        return True

    async def log_out(self):
        return True

    async def disconnect(self):
        pass


def fake_connected(b):
    a = b.account
    a.client = FakeClient()
    a.connected(types.User(id=1, first_name="테스트", phone="820000000000"))
    b.lookup_interval = 0.08
    b.send_interval = 0.08


async def main():
    s = Local()
    s.open_browser = False
    s.app.account.path = None
    if "auth" in sys.argv:
        fake_connected(s.app)
    await s.run()


if __name__ == "__main__":
    asyncio.run(main())
