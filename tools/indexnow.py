"""Tell Bing (and the other IndexNow engines) which pages changed, right after a deploy.

A push re-sends every URL in the sitemap (content changed); the daily scheduled
rebuild only sends the home page and today's day page, the two that change daily."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

SITE = Path(__file__).resolve().parent.parent / "site"
HOST = "islandalmanac.com"
KEY = "3d07500612880ea579a2af577cae0bd4"


def urls() -> list[str]:
    all_urls = re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text())
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        today = dt.datetime.now(ZoneInfo("America/New_York")).date()
        day = f"https://{HOST}/on-this-day/{today:%B}-{today.day}/".lower()
        return [u for u in all_urls if u in (f"https://{HOST}/", day)]
    return all_urls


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
