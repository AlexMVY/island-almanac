"""The /thursday/ page: every "Three for Thursday" set that has posted (or posts today), newest first,
each fact with its drawing and source. Called from build_pages.build(); the sets and their dates come
from islandmorning/thursday.py, so the page and Instagram always agree. No page until the first week."""
from __future__ import annotations

import datetime as dt
import shutil
import zoneinfo


def build_thursday(SITE, page, esc, urls, BASE) -> int:
    from islandmorning import art, thursday
    today = dt.datetime.now(zoneinfo.ZoneInfo("America/New_York")).date()
    weeks = list(reversed(thursday.schedule(today)))
    out_dir = SITE / "thursday"
    shutil.rmtree(out_dir, ignore_errors=True)
    if not weeks:
        return 0
    (SITE / "art").mkdir(exist_ok=True)
    parts = []
    for day, s in weeks:
        items = []
        for e in thursday.resolve(s):
            (SITE / "art" / f"{e['art']}.svg").write_text(art.svg(e["art"]))
            place = "Martha's Vineyard" if e["town"] == "Island-wide" else e["town"]
            src = esc(thursday.source_line(e))
            if e.get("url"):
                src = f'<a href="{esc(e["url"])}" rel="nofollow noopener">{src}</a>'
            items.append(f'<li class="card"><img class="cart" src="/art/{e["art"]}.svg" alt="" width="80" height="80" '
                         f'loading="lazy"><div><div class="where">{esc(place)}</div><p>{esc(e["text"])}</p>'
                         f'<div class="src">Source: {src}</div></div></li>')
        parts.append(f'<h2>{day:%B} {day.day}, {day.year} · {esc(s["title"])}</h2><ol class="cards">{"".join(items)}</ol>')
    body = ('<p class="kick">Island Almanac · Thursdays</p><h1>Three for Thursday</h1>'
            '<p class="lede">The story behind what\u2019s still here. Every Thursday on Instagram, three things on '
            'Martha\u2019s Vineyard you can still see today, and how they came to be.</p>'
            + "".join(parts) +
            '<a class="cta" href="https://www.instagram.com/island_almanac/">Follow @island_almanac</a>')
    out_dir.mkdir(parents=True)
    (out_dir / "index.html").write_text(page(
        "/thursday/", "Three for Thursday · Island Almanac",
        "Three for Thursday: every week, three things on Martha's Vineyard you can still see today, and the story behind each.",
        body, [("Island Almanac", "/"), ("Three for Thursday", "/thursday/")], collection=True))
    urls.append((f"{BASE}/thursday/", "0.6"))
    return len(weeks)
