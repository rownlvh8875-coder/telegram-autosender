"""Build the portable Windows app from pinned, hash-checked distributions. No pip needed."""

import argparse
import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PYTHON = "https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip"
PYTHON_HASH = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"


def fetch(url, sha256, cache=None):
    name = url.split("/")[-1]
    path = cache / name if cache else None
    if path and path.is_file():
        data = path.read_bytes()
    else:
        print("Downloading", name, flush=True)
        with urlopen(url, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("SHA-256 mismatch for " + name)
    return io.BytesIO(data)


def build_deps(runtime, cache=None):
    deps = json.loads((ROOT / "tools/dependencies.json").read_text(encoding="utf-8"))
    with TemporaryDirectory(dir=runtime) as scratch:
        archive = Path(scratch) / "dependencies.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as dest:
            for dep in deps:
                data = fetch(**dep, cache=cache)
                if dep["url"].endswith(".whl"):
                    with zipfile.ZipFile(data) as whl:
                        for name in whl.namelist():
                            if name.endswith(("/", ".dist-info/RECORD")):
                                continue
                            dest.writestr(name, whl.read(name))
                else:
                    # pyaes is published as source. Read only the known pure Python files, never run setup.py.
                    with tarfile.open(fileobj=data, mode="r:gz") as src:
                        for name in [
                            "__init__.py",
                            "aes.py",
                            "blockfeeder.py",
                            "util.py",
                            "LICENSE.txt",
                        ]:
                            path = (
                                "pyaes-1.6.1/"
                                + ("" if name == "LICENSE.txt" else "pyaes/")
                                + name
                            )
                            dest.writestr("pyaes/" + name, src.extractfile(path).read())
        archive.replace(runtime / "dependencies.zip")
    (runtime / "python313._pth").write_bytes(
        b"python313.zip\r\n.\r\n..\\app\r\ndependencies.zip\r\n"
    )


def full_build(cache):
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    target = out / "SendWing_2.1.0_Windows_x64.zip"
    with TemporaryDirectory(dir=out) as temp:
        runtime = Path(temp) / "runtime"
        with zipfile.ZipFile(fetch(PYTHON, PYTHON_HASH, cache)) as python:
            python.extractall(runtime)
        build_deps(runtime, cache)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=7) as z:
            for path in sorted(runtime.iterdir()):
                z.write(path, "SendWing/runtime/" + path.name)
            for path in [
                ROOT / "Start.cmd",
                ROOT / "사용안내.txt",
                *sorted((ROOT / "app").iterdir()),
            ]:
                if not path.is_file() or path.suffix not in (
                    ".cmd",
                    ".txt",
                    ".py",
                    ".js",
                    ".json",
                    ".css",
                    ".html",
                    ".svg",
                ):
                    continue
                data = path.read_bytes()
                if path.suffix in (".cmd", ".txt"):
                    data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                z.writestr("SendWing/" + path.relative_to(ROOT).as_posix(), data)
    with zipfile.ZipFile(target) as built:
        if built.testzip():
            raise ValueError("Corrupt ZIP")
    print(target, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cache", type=Path, help="Local directory of original archives"
    )
    parser.add_argument(
        "--runtime",
        type=Path,
        help="Install dependencies into this unpacked embedded Python runtime only",
    )
    options = parser.parse_args()
    if options.runtime:
        build_deps(options.runtime, options.cache)
    else:
        full_build(options.cache)
