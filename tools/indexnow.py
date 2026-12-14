"""Tell Bing (and the other IndexNow engines) which pages changed, right after a deploy.

Sends only the pages whose content changed since the last deploy. build_pages.py works that
out by comparing each page with pagestate.json on the live site, and writes the list to
.indexnow-urls.txt. Pinging every page on every push gets a site's pings ignored."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "islandalmanac.com"
KEY = "3d07500612880ea579a2af577cae0bd4"


def urls() -> list[str]:
    f = ROOT / ".indexnow-urls.txt"
    if not f.exists():
        return []
    return [u for u in f.read_text().split() if u.startswith(f"https://{HOST}/")]


def main() -> int:
    batch = urls()
    if not batch:
        print("indexnow: nothing to send")
        return 0
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt",
                       "urlList": batch[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"indexnow: sent {len(batch)} urls, HTTP {r.status}")
    except urllib.error.HTTPError as e:   # never fail the deploy over this
        print(f"indexnow: HTTP {e.code} {e.read()[:200]!r}")
    except Exception as e:  # noqa: BLE001
        print(f"indexnow: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
