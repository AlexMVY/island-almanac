"""Download the images listed in archive/approved.json (each checked by hand as
free to reuse) from Digital Commonwealth's image storage into archive/img/."""
import json
import time
from pathlib import Path

import requests

ARCHIVE = Path(__file__).resolve().parent.parent / "archive"
BASE = "https://bpldcassets.blob.core.windows.net/derivatives/{key}/{size}.jpg"
HEADERS = {"User-Agent": "IslandAlmanac/1.0 (islandalmanac.com)"}

items = json.loads((ARCHIVE / "approved.json").read_text())
(ARCHIVE / "img").mkdir(exist_ok=True)
ok = 0
for it in items:
    dest = ARCHIVE / it["file"]
    if dest.exists():
        ok += 1
        continue
    for size in ("image_access_2000", "image_access_800"):
        r = requests.get(BASE.format(key=it["image_key"], size=size), headers=HEADERS, timeout=60)
        if r.ok and r.headers.get("content-type", "").startswith("image"):
            dest.write_bytes(r.content)
            ok += 1
            print("ok", size, it["id"], len(r.content) // 1024, "KB")
            break
    else:
        print("FAILED", it["id"], r.status_code)
    time.sleep(0.3)
print(f"{ok}/{len(items)} images")
