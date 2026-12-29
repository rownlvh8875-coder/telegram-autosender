"""Rebuild the bundled offline Unicode 15.1 palette with Korean CLDR 45 labels."""

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import urlopen

DEST = Path(__file__).resolve().parents[1] / "app" / "emoji-data.json"
CLDR = "https://raw.githubusercontent.com/unicode-org/cldr/release-45/common/"


def read(url, digest):
    with urlopen(url, timeout=45) as res:
        data = res.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected data for " + url)
    return data.decode("utf-8")


def build(source, annotations):
    names, words = {}, {}
    for xml in annotations:
        for entry in ET.fromstring(xml).iter("annotation"):
            key = entry.get("cp")
            if entry.get("type") == "tts":
                names[key] = entry.text
            else:
                words[key] = (entry.text or "").split(" | ")
    categories = {}
    for line in source.splitlines():
        if line.startswith("# group: "):
            group = line.split(": ", 1)[1]
            continue
        if "; fully-qualified" not in line:
            continue
        spec, note = line.split(";", 1)
        cp = "".join(chr(int(t, 16)) for t in spec.split())
        english = re.split(r"\bE\d+\.\d+ ", note, maxsplit=1)[1]
        key = cp.replace("\ufe0f", "")
        # Variations share the base emoji's search terms.
        base = re.sub("[\U0001f3fb-\U0001f3ff]", "", key)
        rows = categories.setdefault(group, {})
        if base != key and base in rows:
            rows[base][-1].append(cp)
        else:
            title = names.get(key) or english
            keywords = " ".join(w for w in words.get(key, []) if w not in title)
            rows[key] = [cp, title, keywords, english, []]
    result = [
        [row if row[-1] else row[:-1] for row in rows.values()]
        for rows in categories.values()
    ]
    assert len(result) == 9
    assert (
        sum(1 + (len(r[4]) if len(r) > 4 else 0) for rows in result for r in rows)
        == 3773
    )
    DEST.write_bytes(
        (json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    )


if __name__ == "__main__":
    build(
        read(
            "https://www.unicode.org/Public/emoji/15.1/emoji-test.txt",
            "d876ee249aa28eaa76cfa6dfaa702847a8d13b062aa488d465d0395ee8137ed9",
        ),
        [
            read(
                CLDR + "annotations/ko.xml",
                "e25811c33f8b6d80dfe3d86b4e0307df764184acc5a14e93cbb2d8888a69d271",
            ),
            read(
                CLDR + "annotationsDerived/ko.xml",
                "f9aae5d45f30a5e0f6fe44307649a6612bb8b6b11e07e0fe6d3aefe7653c7e78",
            ),
        ],
    )
