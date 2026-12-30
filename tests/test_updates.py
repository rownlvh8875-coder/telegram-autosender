"""Offline updater tests, including a simulated Windows file lock and rollback."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request

import updater as u
from contacts import Notice
from start import Local

IMAGE = (
    b"MZ"
    + bytes(58)
    + (64).to_bytes(4, "little")
    + b"PE\0\0\x64\x86"
    + bytes(18)
    + b"\x0b\x02"
)
ASSET = dict(
    name="SendWing.exe",
    size=len(IMAGE),
    digest="sha256:" + u.sha(IMAGE),
    id=37,
    state="uploaded",
)
RELEASE = dict(draft=False, prerelease=False, tag_name="v2.10.0", assets=[ASSET])
CONFIRM = dict(confirm=True, version=RELEASE["tag_name"], tag="")


class UpdateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.file = Path(d.name) / "연락처 도구.exe"
        self.file.write_bytes(b"original")
        self.info = u.release(RELEASE)
        with patch.dict(os.environ, LOCALAPPDATA=d.name):
            self.updater = u.Updater(self.file)
        self.updater.disabled_file = Path(d.name) / "settings" / "updates.off"

    def test_stable_version_order(self):
        self.assertGreater(u.version("v2.10.0"), u.version("v2.9.9"))
        self.assertIsNone(u.release({**RELEASE, "tag_name": u.VERSION}))
        self.assertIsNone(u.release({**RELEASE, "tag_name": "v1.0.0"}))
        for wrong in (
            dict(draft=True),
            dict(prerelease=True),
            dict(tag_name="v2.0.0-beta"),
            dict(assets=[ASSET, ASSET]),
            dict(assets=[]),
        ):
            with self.assertRaises(Notice):
                u.release({**RELEASE, **wrong})

    def test_bad_assets(self):
        for fields in (
            dict(state="pending"),
            dict(name="installer.exe"),
            dict(name="OneByOne.exe"),
            dict(size=u.LIMIT + 1),
            dict(id="../../"),
            dict(digest=None),
            dict(digest="sha1:123"),
        ):
            with self.assertRaises(Notice):
                u.release({**RELEASE, "assets": [{**ASSET, **fields}]})

    def test_legacy_alias(self):
        legacy = {**ASSET, "name": "OneByOne.exe", "id": 72}
        self.assertEqual(u.release({**RELEASE, "assets": [legacy, ASSET]}), self.info)

    def test_redirects(self):
        redir = u.ReleaseRedirect()
        request = Request(
            u.API + "/assets/37", headers={"Accept": "application/octet-stream"}
        )
        for url in (
            "http://release-assets.githubusercontent.com/X",
            "https://release-assets.githubusercontent.com.attacker.invalid/X",
            "https://other.invalid/",
        ):
            with self.assertRaises(Notice):
                redir.redirect_request(request, None, 302, "", {}, url)
        with self.assertRaises(Notice):
            redir.redirect_request(
                Request(u.API + "/latest"),
                None,
                302,
                "",
                {},
                "https://release-assets.githubusercontent.com/X",
            )
        url = "https://release-assets.githubusercontent.com/X"
        self.assertEqual(
            redir.redirect_request(request, None, 302, "", {}, url).full_url, url
        )

    def test_integrity(self):
        for image in (b"", IMAGE[:-1], IMAGE[:-1] + b"!", bytes(len(IMAGE))):
            with self.assertRaises(Notice):
                u.swap(self.file, self.updater.original, image, self.info)
        fake = b"MZ" + bytes(200)
        with self.assertRaises(Notice):
            u.verify(fake, u.Release(self.info.tag, 37, len(fake), u.sha(fake)))
        self.assertEqual(self.file.read_bytes(), b"original")

    def test_rollback(self):
        rename = Path.rename

        def blocked(path, target):
            if path.suffix == ".tmp":
                raise PermissionError
            return rename(path, target)

        with patch.object(Path, "rename", blocked), self.assertRaises(PermissionError):
            u.swap(self.file, self.updater.original, IMAGE, self.info)
        self.assertEqual(self.file.read_bytes(), b"original")
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_no_overwrite(self):
        self.file.write_bytes(b"changed by another process")
        with self.assertRaises(Notice):
            u.swap(self.file, self.updater.original, IMAGE, self.info)
        self.assertEqual(self.file.read_bytes(), b"changed by another process")

    async def test_approval_and_install(self):
        with patch.object(u, "get", side_effect=[json.dumps(RELEASE), IMAGE]) as get:
            info = await self.updater.command("update_check", {})
            self.assertEqual(info["available"], RELEASE["tag_name"])
            for fields in ({"confirm": False}, {"version": "v2.9.9"}):
                with self.assertRaises(Notice):
                    await self.updater.command("update_install", {**CONFIRM, **fields})
            self.assertEqual(get.call_count, 1)
            await self.updater.command("update_install", CONFIRM)
            get.assert_called_with("/assets/37", asset=True, limit=len(IMAGE))
        self.assertEqual(self.file.read_bytes(), IMAGE)
        self.assertEqual(next(self.file.parent.glob("*.bak")).read_bytes(), b"original")
        self.assertEqual(self.updater.relaunch, u.sha(IMAGE))

    async def test_preference_and_offline(self):
        for option in [False, True]:
            state = await self.updater.command("update_settings", {"auto": option})
            self.assertEqual(state["automatic"], option)
        self.updater.offered = self.info
        with (
            patch.object(u, "get", side_effect=TimeoutError),
            self.assertRaises(Notice),
        ):
            await self.updater.command("update_check", {})
        self.assertFalse(self.updater.running)
        self.assertIsNone(self.updater.offered)

    async def test_job_and_stale_view(self):
        local = Local()
        self.addCleanup(local.server_close)
        local.updater = self.updater
        local.updater.offered = self.info
        with patch.object(u, "get") as get:
            for job, tag in (("조회", ""), ("전송", ""), ("", "changed")):
                local.app.job = job
                local.app.tag = tag
                with self.assertRaises(Notice):
                    await local.handle_api({"op": "update_install", **CONFIRM})
            get.assert_not_called()
        self.assertFalse(local.quit.is_set())

    async def test_parallel_updates(self):
        self.updater.running = True
        with self.assertRaises(Notice):
            await self.updater.command("update_install", CONFIRM)
        self.updater.running = False
        self.updater.offered = self.info
        with (
            patch.object(u, "get", return_value=b"truncated"),
            self.assertRaises(Notice),
        ):
            await self.updater.command("update_install", CONFIRM)
        self.assertIsNone(self.updater.relaunch)
        self.assertEqual(self.file.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main(verbosity=2)
