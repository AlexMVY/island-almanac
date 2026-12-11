"""Static pages for search engines: one page per day of the year, one per year, plus sitemap and robots.

Runs after tools/build_site.py in the site workflow (it reads the weather history that script writes).
Sad or death-related events (events.SOMBER) stay off these pages, as they do on prints.

    python tools/build_pages.py
"""
import calendar
import datetime as dt
import html
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from islandmorning.almanac_data.events import DATED, SOURCES, SOMBER  # noqa: E402
from tools.build_site import year_events  # noqa: E402

SITE = ROOT / "site"
BASE = "https://islandalmanac.com"
MONTHS = list(calendar.month_name)[1:]
TODAY = dt.date.today().isoformat()
esc = html.escape


def slug(m: int, d: int) -> str:
    return f"{MONTHS[m - 1].lower()}-{d}"


def days_of_year():
    d = dt.date(2024, 1, 1)                     # a leap year, so February 29 gets a page
    while d.year == 2024:
        yield d.month, d.day
        d += dt.timedelta(days=1)


def src_link(key: str) -> str:
    name, url = SOURCES.get(key, ("", ""))
    if not name:
        return ""
    return f'<a href="{esc(url)}" rel="nofollow noopener">{esc(name)}</a>' if url else esc(name)


def records(m: int, d: int) -> list[str]:
    """Edgartown's records for the date, from the NOAA history the site build writes."""
    f = SITE / "history" / f"{m:02d}-{d:02d}.json"
    if not f.exists():
        return []
    ys = json.loads(f.read_text()).get("y", {})
    def best(i, hi=True):
        vals = [(v[i], y) for y, v in ys.items() if isinstance(v[i], (int, float))]
        if not vals:
            return None
        return max(vals) if hi else min(vals)
    out = []
    h, l, p, s = best(0), best(1, False), best(2), best(3)
    if h: out.append(f"Warmest: {h[0]}°F in {h[1]}")
    if l: out.append(f"Coldest: {l[0]}°F in {l[1]}")
    if p and p[0] > 0: out.append(f"Wettest: {p[0]} inches of rain in {p[1]}")
    if s and s[0] > 0: out.append(f"Snowiest: {s[0]} inches in {s[1]}")
    if ys:
        out.append(f"Records kept since {min(ys)}")
    return out


CSS = """:root{--page:#FAEEDA;--ink:#042C53;--soft:#4F6077;--line:#E3D2B6;--accent:#EF9F27}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:17px/1.6 Inter,system-ui,sans-serif}
a{color:inherit}h1,h2{font-family:Lora,Georgia,serif;font-weight:500;line-height:1.1;margin:0 0 .4em}
header,main,footer{max-width:820px;margin:0 auto;padding:0 20px}header{display:flex;justify-content:space-between;align-items:center;padding-top:22px;padding-bottom:22px;border-bottom:1px solid var(--line)}
.brand{font:500 22px Lora,Georgia,serif;text-decoration:none;display:flex;gap:10px;align-items:center}.brand img{width:30px;height:30px}
nav a{font-size:14px;color:var(--soft);margin-left:16px}main{padding-top:34px;padding-bottom:40px}
h1{font-size:clamp(34px,6vw,54px)}.kick{font:600 12px Inter,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#2563A6;margin:0 0 6px}
.lede{font:italic 19px/1.5 Lora,Georgia,serif;color:var(--soft);margin:0 0 28px}
ol.events{list-style:none;padding:0;margin:0 0 30px}ol.events li{padding:16px 0;border-top:1px solid var(--line)}
.yr{font:500 26px Lora,Georgia,serif;display:block}.where{font-size:13px;color:var(--soft);letter-spacing:.04em}
.src{font-size:13px;color:var(--soft);margin-top:4px}.framethis{display:inline-block;margin-top:8px;font-size:13px;font-weight:600;color:var(--ink);text-decoration:none;border-bottom:1px solid currentColor}.framethis:after{content:" →"}.box{background:#FFF8EC;border:1px solid var(--line);border-radius:10px;padding:16px 20px;margin:0 0 28px}
.box ul{margin:6px 0 0;padding-left:18px}.cta{display:inline-block;background:var(--accent);color:var(--ink);font-weight:600;text-decoration:none;padding:12px 22px;border-radius:999px;margin:6px 0 30px}
.pn{display:flex;justify-content:space-between;gap:12px;border-top:1px solid var(--line);padding-top:18px;font-size:15px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:22px}.grid h2{font-size:22px}.grid ul{list-style:none;padding:0;margin:0;columns:2;font-size:15px}
.years{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:15px}footer{font-size:13px;color:var(--soft);padding-bottom:40px;border-top:1px solid var(--line);padding-top:18px}
"""


def page(path: str, title: str, desc: str, body: str, crumbs: list[tuple[str, str]]) -> str:
    url = f"{BASE}{path}"
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{BASE}{p}"} for i, (n, p) in enumerate(crumbs)]}
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/brand/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Lora:ital,wght@0,500;1,400&display=swap" rel="stylesheet">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body>
<header><a class="brand" href="/"><img src="/favicon.svg" alt="">Island Almanac</a>
<nav><a href="/on-this-day/">Every day</a><a href="/year/">By year</a><a href="/#print">Frame a day</a></nav></header>
<main>
{body}
</main>
<footer>Island Almanac · Martha's Vineyard, Massachusetts · <a href="/">islandalmanac.com</a> · <a href="https://www.instagram.com/island_almanac/">@island_almanac</a></footer>
</body>
</html>
"""


def build():
    for sub in ("on-this-day", "year"):
        shutil.rmtree(SITE / sub, ignore_errors=True)
    by_day = defaultdict(list)
    for m, d, y, t, town, art, key, *_ in DATED:
        if (m, d, y) not in SOMBER:
            by_day[(m, d)].append((y, t, town, key))
    by_year = defaultdict(list)
    for y, t, m, d, town, art in year_events():
        by_year[y].append((m, d, t, town))
    urls = [(f"{BASE}/", "1.0")]
    days = list(days_of_year())

    # One page per day
    for i, (m, d) in enumerate(days):
        name = f"{MONTHS[m - 1]} {d}"
        evs = sorted(by_day.get((m, d), []))
        recs = records(m, d)
        if evs:
            first, last = evs[0][0], evs[-1][0]
            span = f"from {first} to {last}" if first != last else (f"in {first}" if len(evs) == 1 else f"all in {first}")
            lede = (f"One moment from Martha's Vineyard history on {name}, {span}." if len(evs) == 1
                    else f"{len(evs)} moments from Martha's Vineyard history on {name}, {span}.")
            items = "\n".join(
                f'<li><span class="yr"><a href="/year/{y}/">{y}</a></span>{esc(t)}'
                f'<div class="where">{esc(town if town != "Island-wide" else "Martha\'s Vineyard")}</div>'
                f'<div class="src">Source: {src_link(k)}</div>'
                + (f'<a class="framethis" href="/#print-{y}-{m:02d}-{d:02d}">Frame this day</a>' if 1850 <= y <= dt.date.today().year else "")
                + '</li>' for y, t, town, k in evs)
            listing = f'<ol class="events">{items}</ol>'
            frame_year = max(y for y, *_ in evs if y >= 1850) if any(y >= 1850 for y, *_ in evs) else 1990
            desc = f"What happened on Martha's Vineyard on {name}? {evs[-1][1][:110]}"
        else:
            lede = f"No dated event from Martha's Vineyard history is on record for {name} yet."
            listing = '<p>Know a story for this date? <a href="https://www.instagram.com/island_almanac/">Send it on Instagram</a>.</p>'
            frame_year = 1990
            desc = f"Martha's Vineyard on {name}: Edgartown weather records and island history from Island Almanac."
        rec_html = ("<div class=\"box\"><strong>Edgartown weather on " + esc(name) + "</strong><ul>"
                    + "".join(f"<li>{esc(r)}</li>" for r in recs) + "</ul></div>") if recs else ""
        pm, pd = days[i - 1]
        nm, nd = days[(i + 1) % len(days)]
        body = f"""<p class="kick">On this day on Martha's Vineyard</p>
<h1>{esc(name)}</h1>
<p class="lede">{esc(lede)}</p>
{listing}
{rec_html}
<a class="cta" href="/#print-{frame_year}-{m:02d}-{d:02d}">Frame a page for {esc(name)}</a>
<div class="pn"><a href="/on-this-day/{slug(pm, pd)}/">← {MONTHS[pm - 1]} {pd}</a><a href="/on-this-day/#{MONTHS[m - 1].lower()}">All of {MONTHS[m - 1]}</a><a href="/on-this-day/{slug(nm, nd)}/">{MONTHS[nm - 1]} {nd} →</a></div>"""
        path = f"/on-this-day/{slug(m, d)}/"
        out = SITE / path.strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(path, f"{name} in Martha's Vineyard History · Island Almanac", desc, body,
                            [("Island Almanac", "/"), ("On this day", "/on-this-day/"), (name, path)]))
        urls.append((f"{BASE}{path}", "0.7" if evs else "0.4"))

    # Index of every day
    months_html = ""
    for mi, mname in enumerate(MONTHS, 1):
        links = "".join(f'<li><a href="/on-this-day/{slug(m, d)}/">{d}</a>{" ·" if by_day.get((m, d)) else ""}</li>'
                        for m, d in days if m == mi)
        months_html += f'<section id="{mname.lower()}"><h2>{mname}</h2><ul>{links}</ul></section>'
    body = f"""<p class="kick">Martha's Vineyard history</p><h1>On this day</h1>
<p class="lede">Pick a date to see what happened on the island, from the 1600s to today. A dot marks days with a dated event.</p>
<div class="grid">{months_html}</div>"""
    (SITE / "on-this-day").mkdir(exist_ok=True)
    (SITE / "on-this-day" / "index.html").write_text(page(
        "/on-this-day/", "On This Day in Martha's Vineyard History · Island Almanac",
        "Every day of the year in Martha's Vineyard history: dated island events, sources and Edgartown weather records.",
        body, [("Island Almanac", "/"), ("On this day", "/on-this-day/")]))
    urls.append((f"{BASE}/on-this-day/", "0.9"))

    # One page per year
    years = sorted(by_year)
    for y in years:
        evs = sorted(by_year[y], key=lambda e: (e[0] or 13, e[1] or 0))
        items = []
        for m, d, t, town in evs:
            when = f'<a href="/on-this-day/{slug(m, d)}/">{MONTHS[m - 1]} {d}</a>' if m and d else ""
            items.append(f'<li><span class="where">{when}</span><div>{esc(t)}</div>'
                         f'<div class="where">{esc(town if town != "Island-wide" else "Martha\'s Vineyard")}</div></li>')
        k = years.index(y)
        prev_y, next_y = (years[k - 1] if k else None), (years[k + 1] if k + 1 < len(years) else None)
        dated = [e for e in evs if e[0] and e[1]]
        frame = f'<a class="cta" href="/#print-{y}-{dated[0][0]:02d}-{dated[0][1]:02d}">Frame a day from {y}</a>' if dated and y >= 1850 else ""
        body = f"""<p class="kick">Martha's Vineyard history</p><h1>{y}</h1>
<p class="lede">What happened on the island in {y}.</p>
<ol class="events">{''.join(items)}</ol>
{frame}
<div class="pn">{f'<a href="/year/{prev_y}/">← {prev_y}</a>' if prev_y else '<span></span>'}<a href="/year/">All years</a>{f'<a href="/year/{next_y}/">{next_y} →</a>' if next_y else '<span></span>'}</div>"""
        path = f"/year/{y}/"
        out = SITE / "year" / str(y) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(path, f"Martha's Vineyard in {y} · Island Almanac",
                            f"What happened on Martha's Vineyard in {y}: {evs[0][2][:120]}", body,
                            [("Island Almanac", "/"), ("By year", "/year/"), (str(y), path)]))
        urls.append((f"{BASE}{path}", "0.5"))
    by_c = defaultdict(list)
    for y in years:
        by_c[y // 100 * 100].append(y)
    yhtml = "".join(f'<h2>{c}s</h2><div class="years">' + "".join(f'<a href="/year/{y}/">{y}</a>' for y in ys) + "</div>"
                    for c, ys in sorted(by_c.items()))
    body = f'<p class="kick">Martha\'s Vineyard history</p><h1>By year</h1><p class="lede">{len(years)} years of island history, from {years[0]} to {years[-1]}.</p>{yhtml}'
    (SITE / "year").mkdir(exist_ok=True)
    (SITE / "year" / "index.html").write_text(page("/year/", "Martha's Vineyard History by Year · Island Almanac",
        "Martha's Vineyard history year by year, from the 1600s to today.", body,
        [("Island Almanac", "/"), ("By year", "/year/")]))
    urls.append((f"{BASE}/year/", "0.8"))

    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{u}</loc><lastmod>{TODAY}</lastmod><priority>{p}</priority></url>" for u, p in urls]
    sm.append("</urlset>")
    (SITE / "sitemap.xml").write_text("\n".join(sm) + "\n")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /history/\n\nSitemap: {BASE}/sitemap.xml\n")
    print(f"wrote {len(days)} day pages, {len(years)} year pages, sitemap with {len(urls)} urls")


def check_weather_claims():
    """Log any 'on record' weather fact that the NOAA history doesn't back up, so it can be fixed."""
    import operator as o
    hist = {}
    for f in (SITE / "history").glob("*.json"):
        hist[f.stem] = json.loads(f.read_text()).get("y", {})
    if not hist:
        return
    for m, d, y, t, *_rest in DATED:
        if len(_rest) < 3 or _rest[2] != "noaa_edg":
            continue
        tl = t.lower()
        i, cmp = ((2, o.gt) if "rain" in tl else (3, o.gt) if "inches of snow" in tl else
                  (0, o.lt) if "never got above" in tl else (1, o.gt) if "never fell below" in tl else
                  (1, o.lt) if ("fell to" in tl or "below zero" in tl or "dropped" in tl) else (0, o.gt))
        best = None
        for md, ys in hist.items():
            if int(md[:2]) != m:
                continue
            for v in ys.values():
                x = v[i]
                if isinstance(x, (int, float)) and (best is None or cmp(x, best)):
                    best = x
        v = hist.get(f"{m:02d}-{d:02d}", {}).get(str(y))
        mine = v[i] if v else None
        if "record" in tl and mine != best:
            print(f"WEATHER CLAIM CHECK: {m}/{d}/{y} has {mine}, month record is {best}: {t}")


if __name__ == "__main__":
    build()
    check_weather_claims()
