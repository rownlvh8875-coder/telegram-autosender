"""Create a single Windows x64 EXE with an offline runtime and application."""

from __future__ import annotations

import argparse
import base64
import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from runtime import PYTHON, PYTHON_HASH, ROOT, build_deps, fetch

RES_TOOL = "github.com/tc-hib/go-winres@v0.3.3"


def put(dest, name, data, compression=ZIP_DEFLATED):
    entry = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    entry.compress_type = compression
    dest.writestr(entry, data)


def bundle(work, cache):
    stage = work / "runtime"
    stage.mkdir()
    build_deps(stage, cache)
    with (
        ZipFile(stage / "dependencies.zip") as original,
        ZipFile(work / "deps.zip", "w") as deps,
    ):
        for name in sorted(original.namelist()):
            put(deps, name, original.read(name), ZIP_STORED)
    with ZipFile(work / "payload.zip", "w") as payload:
        with ZipFile(fetch(PYTHON, PYTHON_HASH, cache)) as py:
            for name in sorted(py.namelist()):
                if name not in ("python313._pth", "pythonw.exe", "python.cat"):
                    put(payload, "runtime/" + name, py.read(name))
        put(payload, "runtime/python313._pth", (stage / "python313._pth").read_bytes())
        put(payload, "runtime/dependencies.zip", (work / "deps.zip").read_bytes())
        for name in (
            "start.py",
            "desk.js",
            "desk.css",
            "vault.py",
            "account.py",
            "batch.py",
            "contacts.py",
            "ui.js",
            "grid.js",
            "emojis.js",
            "emoji-data.json",
            "UNICODE.txt",
            "emoji_packs.py",
            "updates.js",
            "updater.py",
            "style.css",
            "index.html",
            "sendwing.css",
            "sendwing.svg",
            "airmail.svg",
            "horizon.svg",
        ):
            put(
                payload,
                "app/" + name,
                (ROOT / "app" / name).read_bytes().replace(b"\r\n", b"\n"),
            )
        put(
            payload,
            "사용안내.txt",
            (ROOT / "사용안내.txt").read_bytes().replace(b"\r\n", b"\n"),
        )
        goroot = Path(
            subprocess.check_output(
                ["go", "env", "GOROOT"], cwd=work, text=True
            ).strip()
        )
        put(
            payload,
            "GO-LICENSE.txt",
            (goroot / "LICENSE").read_bytes().replace(b"\r\n", b"\n"),
        )
    with ZipFile(work / "payload.zip") as z:
        if z.testzip():
            raise RuntimeError("Corrupted embedded archive")


def build(cache=None):
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in ("go.mod", "main_windows.go"):
            shutil.copy(ROOT / "launcher" / name, work / name)
        res = work / "winres"
        res.mkdir()
        shutil.copy(ROOT / "launcher/winres/winres.json", res / "winres.json")
        (res / "icon.png").write_bytes(
            base64.b64decode((ROOT / "launcher/winres/icon.b64").read_bytes())
        )
        bundle(work, cache)
        subprocess.run(
            ["go", "run", RES_TOOL, "make", "--arch", "amd64"], cwd=work, check=True
        )
        target = dist / "SendWing.exe"
        env = {**os.environ, "GOOS": "windows", "GOARCH": "amd64", "CGO_ENABLED": "0"}
        subprocess.run(
            [
                "go",
                "build",
                "-trimpath",
                "-buildvcs=false",
                "-ldflags=-H=windowsgui -buildid=",
                "-o",
                str(target),
                ".",
            ],
            env=env,
            cwd=work,
            check=True,
        )
        image = target.read_bytes()
        data = (work / "payload.zip").read_bytes()
        if not image.startswith(b"MZ") or image.count(data) != 1:
            raise ValueError("Bad executable or payload")
        digest = hashlib.sha256(image).hexdigest()
        # Older updaters select this exact filename. Keep both files byte-identical.
        legacy = dist / "OneByOne.exe"
        shutil.copyfile(target, legacy)
        (dist / "SHA256SUMS.txt").write_bytes(
            "".join(f"{digest}  {p.name}\n" for p in (target, legacy)).encode("ascii")
        )
        print(target.name, len(image), digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    build(parser.parse_args().cache)
