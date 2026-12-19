"""Static pages for search engines: one page per day of the year, one per year, plus sitemap and robots.

Runs after tools/build_site.py in the site workflow (it reads the weather history that script writes).
A short list of sad or death-related events (DAYPAGE_SOMBER) appears on the day pages, without a Frame link; they stay off
the topic and year pages, as they do off prints, the calendar and the birthday lookup.

    python tools/build_pages.py
"""
import calendar
import datetime as dt
import html
import hashlib
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import re  # noqa: E402
from islandmorning.almanac_data.events import DATED, FACTS, SOURCES, SOMBER  # noqa: E402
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


SHARE_V = hashlib.md5((ROOT / "site" / "brand" / "share.js").read_bytes()).hexdigest()[:8]   # new file, new address
SHARE_STORIES: dict = {}   # share-picture id -> (entry, month, day), drawn at the end of the build
ARTS: set = set()


# Somber stories that earn a place on their day page: island figures and island events worth knowing,
# at most one per day so sad stories never crowd a date. (month, day, year, opening words)
DAYPAGE_SOMBER = [
    (1, 3, 2015, 'Edward Brooke died at 95. The first Blac'),
    (1, 6, 1901, 'Two-year-old Ruth Crocker died at Gay He'),
    (1, 11, 2020, 'Nelson Bryant of West Tisbury, D-Day par'),
    (1, 12, 2026, 'Rapper and producer John Forté, a Fugees'),
    (1, 14, 1782, 'The brig St. Lawrence was driven onto th'),
    (1, 17, 2007, 'Humorist Art Buchwald, a longtime Vineya'),
    (1, 18, 1884, 'The steamer City of Columbus struck Devi'),
    (1, 19, 1975, 'Painter Thomas Hart Benton died in his s'),
    (1, 20, 1683, 'Sachem Metaark of Gay Head died, a year '),
    (1, 21, 2016, 'Birder Vern Laux died. He helped documen'),
    (1, 23, 2022, 'Historian Robert C. Hayden Jr. died. His'),
    (1, 26, 1824, 'Mutineers on the whaleship Globe killed '),
    (1, 28, 1923, 'Edwin DeVries Vanderhoop died. The Gay H'),
    (2, 10, 2008, 'Roy Scheider died at 75. As Chief Brody '),
    (2, 12, 1722, 'A family paper recorded a girl of about '),
    (2, 21, 2022, "Everett Poole of Poole's Fish Market in "),
    (2, 24, 1893, 'The brig Aquatic struck rocks near Cutty'),
    (2, 26, 1934, 'Helen Jernegan died. She had sailed twic'),
    (3, 3, 1942, 'Rev. Oscar Denniston, the Jamaican-born '),
    (3, 9, 1982, "John Belushi was buried at Abel's Hill C"),
    (3, 25, 1990, 'The Menemsha fishing boat Sol e Mar sank'),
    (4, 2, 2012, 'Doris Pope Jackson died. She co-owned Sh'),
    (4, 3, 1818, 'Charles Norton of Edgartown drowned afte'),
    (4, 5, 2020, 'Lee Fierro died at 91. Mrs. Kintner in J'),
    (4, 6, 1923, 'The rum-runner John Dwight was scuttled '),
    (4, 7, 2012, 'Mike Wallace of 60 Minutes died at 93. H'),
    (4, 16, 1942, 'A Coast Guard amphibian sent after a rep'),
    (4, 17, 2022, "Paul Jackson, Edgartown's backyard farme"),
    (4, 18, 1841, 'Capt. Noah Pease of Edgartown died at 87'),
    (4, 25, 2007, 'Polly Hill, who grew her West Tisbury ar'),
    (5, 9, 2010, 'Lena Horne died at 92. Oak Bluffs was am'),
    (5, 10, 1999, 'Shel Silverstein died. He was often foun'),
    (5, 27, 2019, 'Author Tony Horwitz of West Tisbury died'),
    (6, 1, 1928, 'The liner President Garfield rammed and '),
    (6, 9, 1998, 'Painter Loïs Mailou Jones died at 92 and'),
    (6, 13, 2012, 'Gladys Widdiss, Aquinnah Wampanoag elder'),
    (6, 19, 1747, 'Zacheus Mayhew of Edgartown sold Peter, '),
    (6, 30, 1984, 'Playwright Lillian Hellman died near her'),
    (7, 4, 2024, "Gus Ben David died. Felix Neck's first d"),
    (7, 16, 1999, "John F. Kennedy Jr.'s plane went down in"),
    (7, 17, 2001, 'Katharine Graham, publisher of The Washi'),
    (8, 7, 2022, 'Historian David McCullough died at 89. F'),
    (8, 8, 2010, 'Actress Patricia Neal died at her Edgart'),
    (8, 21, 1884, 'The Navy steamer Tallapoosa sank off Eas'),
    (8, 23, 1995, 'Photographer Alfred Eisenstaedt spent th'),
    (8, 30, 2002, 'Craig Kingsbury died at 89. He taught Ro'),
    (9, 1, 1989, 'Baseball commissioner Bart Giamatti died'),
    (9, 5, 1907, 'Capt. William A. Martin died, the island'),
    (9, 8, 1878, 'Capt. Henry Cleaveland died in Tisbury. '),
    (9, 12, 1949, 'Harry T. Burleigh died. The great arrang'),
    (9, 14, 1944, 'The Vineyard Sound lightship went down i'),
    (10, 2, 1769, 'An Edgartown whaleman named Weeks died o'),
    (10, 21, 1841, 'The Tisbury whaling brig William and Jos'),
    (11, 1, 2006, 'Novelist William Styron died on the Vine'),
    (11, 6, 1842, 'Pacific islanders taken aboard the Eastv'),
    (11, 14, 1909, 'Joshua Slocum, first to sail alone aroun'),
    (11, 18, 1938, 'Columnist Rodney Dutcher, whose name is '),
    (11, 19, 1669, "Tisbury's oldest town record was written"),
    (11, 24, 2019, 'The scallop boat Leonardo sank in a stor'),
    (11, 25, 1885, 'Dr. John Pierce died on his 80th birthda'),
    (11, 27, 1898, 'In the Portland Gale, the schooner Islan'),
    (11, 28, 2021, 'John T. Hughes died at 99. He built and '),
    (11, 30, 2000, 'Chris Rebello, who played Michael Brody '),
    (12, 7, 1975, 'Playwright Thornton Wilder died. He kept'),
    (12, 12, 2014, 'Norman Bridwell, creator of Clifford the'),
    (12, 13, 2005, 'Della Hardman, artist, teacher and Gazet'),
    (12, 17, 2024, "Janet Messineo died at 76: the island's "),
    (12, 19, 1929, 'William L. West died at 93, the last Vin'),
    (12, 20, 1834, "Matthew Mayhew, Cape Poge's first keeper"),
    (12, 26, 1857, 'Mutineers killed Archibald Mellen Jr. of'),
]


def story_card(y, m, d, text, town, key, art_name, with_date=True, somber=False) -> str:
    """One story as a card: drawing, date and place, year, text, source, Share (with a preview) and Frame."""
    art_name = art_name or "island"
    ARTS.add(art_name)
    sid = hashlib.md5(f"{y}-{m}-{d}-{text}".encode()).hexdigest()[:10]
    SHARE_STORIES[sid] = ({"kind": "dated", "big": str(y), "text": text, "art": art_name}, m, d)
    day = f"/on-this-day/{slug(m, d)}/"
    place = esc(town if town != "Island-wide" else "Martha's Vineyard")
    where = (f'<a href="{day}">{MONTHS[m - 1]} {d}</a> · {place}' if with_date else place)
    frame = (f'<a class="framethis" href="/frame/#print-{y}-{m:02d}-{d:02d}">Frame this day</a>'
             if 1600 <= y <= dt.date.today().year and not somber else "")
    share_text = f"{MONTHS[m - 1]} {d}, {y} on Martha's Vineyard, from @island_almanac"
    return (f'<li class="card"><img class="cart" src="/art/{art_name}.svg" alt="" width="80" height="80" loading="lazy">'
            f'<div><div class="where">{where}</div><span class="yr"><a href="/year/{y}/">{y}</a></span><p>{esc(text)}</p>'
            f'<div class="src">Source: {src_link(key)}</div>'
            f'<div class="cact"><button class="sbtn" type="button" data-preview data-img="/share/s/{sid}.jpg" data-url="{day}" '
            f'data-text="{esc(share_text)}">Share</button>{frame}</div></div></li>')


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


def daylight(m: int, d: int, name: str) -> str:
    """Sunrise, sunset and day length at Edgartown for the date, so every day page has its own almanac line."""
    from islandmorning.astro import sun_times
    s = sun_times(dt.date(2024, m, d))      # a fixed year keeps the page the same from one build to the next
    fmt = lambda t: t.strftime("%-I:%M %p").lower().replace(" ", "\u00a0")
    hrs, mins = divmod(round(s["day_length"].total_seconds() / 60), 60)
    note = (" One of the longest days of the year." if (m, d) in {(6, 20), (6, 21)} else
            " One of the shortest days of the year." if (m, d) in {(12, 21), (12, 22)} else "")
    return (f'<div class="box"><strong>Daylight in Edgartown on {esc(name)}</strong>'
            f'<p style="margin:.3em 0 0">The sun rises about {fmt(s["sunrise"])} and sets about {fmt(s["sunset"])}, '
            f'giving {hrs} hours {mins} minutes of daylight.{note}</p></div>')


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
ol.cards{list-style:none;padding:0;margin:0 0 30px;display:grid;grid-template-columns:1fr 1fr;gap:14px}
li.card{background:#FFF8EC;border:1.5px solid var(--line);border-radius:16px;padding:16px;display:grid;grid-template-columns:80px 1fr;gap:14px;align-content:start}
.cart{width:80px;height:80px;background:#F3E4CB;border-radius:50%;padding:10px;box-sizing:border-box}
li.card .yr{font-size:28px;margin:2px 0 4px}li.card .yr a{text-decoration:none}li.card p{margin:0 0 6px;font-size:16px;line-height:1.5}
.cact{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:8px}.cact .framethis{margin:0}
.sbtn{font:600 13px Inter,sans-serif;border:1.5px solid var(--ink);background:none;color:var(--ink);border-radius:999px;padding:6px 14px;cursor:pointer}
@media(max-width:760px){ol.cards{grid-template-columns:1fr}li.card{grid-template-columns:60px 1fr;padding:14px}.cart{width:60px;height:60px;padding:7px}}
@media(max-width:640px){header{flex-wrap:wrap;gap:10px}nav{display:flex;flex-wrap:wrap;gap:4px 14px}nav a{margin-left:0}}
.share{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin:0 0 10px}.share button{font:600 15px Inter,sans-serif;min-height:44px;padding:0 20px;border-radius:999px;border:2px solid var(--ink);background:var(--ink);color:var(--page);cursor:pointer}.share a{font-size:14px;color:var(--soft)}
.follow{font-size:15px;color:var(--soft);margin:0 0 26px}.follow a{color:var(--ink);font-weight:600}
.years{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:15px}footer{font-size:13px;color:var(--soft);padding-bottom:40px;border-top:1px solid var(--line);padding-top:18px}
.mbar{position:sticky;top:0;z-index:5;background:var(--page);display:flex;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;gap:6px;padding:10px 0;margin:0 0 18px;border-bottom:1px solid var(--line)}.mbar a{flex:none;margin:0;font:600 13px Inter,sans-serif;padding:5px 11px;border-radius:999px;border:1.5px solid var(--line);text-decoration:none;color:var(--ink)}.mbar a:hover{border-color:var(--accent)}.mbar a.on{background:var(--ink);color:var(--page);border-color:var(--ink)}
.otd section{scroll-margin-top:70px;margin:0 0 34px}.mh{display:flex;align-items:center;gap:16px;border-radius:18px;padding:12px 20px;margin:0 0 6px}.mh img{width:64px;height:64px;flex:none}.mh h2{font-size:32px;margin:0}.mh p{margin:2px 0 0;font:italic 15px/1.4 Lora,Georgia,serif}
ol.sl{list-style:none;padding:0;margin:0}ol.sl a{display:grid;grid-template-columns:44px 96px 1fr;gap:14px;align-items:baseline;padding:11px 6px;border-bottom:1px solid var(--line);text-decoration:none}ol.sl a:hover .t{text-decoration:underline}ol.sl a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.sl .n{font:500 26px/1 Lora,Georgia,serif}.sl .y{font:600 12px Inter,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#2563A6}.sl .y b{color:var(--ink)}.sl .t{font-size:15.5px;line-height:1.45}.sl li.today a{background:#FFF8EC;border-radius:10px;box-shadow:inset 3px 0 0 var(--accent)}
@media(max-width:600px){ol.sl a{grid-template-columns:36px 1fr;gap:2px 10px}.sl .n{grid-row:span 2}.mh h2{font-size:28px}.mh img{width:52px;height:52px}}
"""


ISLAND = {"@type": "Place", "name": "Martha's Vineyard",
          "sameAs": "https://en.wikipedia.org/wiki/Martha%27s_Vineyard",
          "geo": {"@type": "GeoCoordinates", "latitude": 41.39, "longitude": -70.62},
          "containedInPlace": {"@type": "State", "name": "Massachusetts"}}
PUBLISHER = {"@type": "Organization", "name": "Island Almanac", "url": f"{BASE}/",
             "logo": f"{BASE}/brand/icon.png", "sameAs": ["https://www.instagram.com/island_almanac/"]}


def story(y, m, d, text, town, key=None) -> dict:
    """One island story as schema.org data: what, when, where, and the source it came from."""
    item = {"@type": "CreativeWork", "name": text if len(text) <= 110 else text[:107].rsplit(" ", 1)[0] + "...",
            "text": text, "temporalCoverage": f"{y:04d}-{m:02d}-{d:02d}" if m and d else str(y),
            "spatialCoverage": ISLAND if town in ("", "Island-wide", None) else
            {"@type": "Place", "name": f"{town}, Martha's Vineyard", "containedInPlace": ISLAND}}
    name, url = SOURCES.get(key, ("", "")) if key else ("", "")
    if name:
        item["citation"] = {"@type": "CreativeWork", "name": name, **({"url": url} if url else {})}
    return item


def clip(text: str, n: int = 155) -> str:
    """Trim to search-snippet length at a word boundary."""
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def facts_n(n: int) -> str:
    return f"{n} Fact" if n == 1 else f"{n} Facts"


def seo_title(*options: str) -> str:
    """First option that fits a search-result title (about 62 characters), else the shortest."""
    return next((o for o in options if len(o) <= 62), min(options, key=len))


def topics_for(text: str, town: str) -> list[tuple[str, str]]:
    """Topic hubs a story belongs to (slug, label)."""
    out = []
    for slug_, _title, label, _desc, pat, towns in TOPICS:
        ex = EXCLUDE.get(slug_)
        if ((pat and re.search(pat, text, re.I)) or (towns and town in towns)) and not (ex and re.search(ex, text, re.I)):
            out.append((slug_, label))
    return out


FOOTER = (SITE / "brand" / "footer.html").read_text().strip().replace("{YEAR}", str(__import__("datetime").date.today().year))


def sync_footer():
    """Home and the frame page are hand-written; keep their footer the same as every built page."""
    import re as _re
    for f in (SITE / "index.html", SITE / "frame" / "index.html"):
        t = f.read_text()
        t2 = _re.sub(r"<!--sitefoot-->.*?<!--/sitefoot-->", lambda _m: f"<!--sitefoot-->{FOOTER}<!--/sitefoot-->", t, flags=_re.S)
        if t2 != t:
            f.write_text(t2)


def page(path: str, title: str, desc: str, body: str, crumbs: list[tuple[str, str]],
         stories: list | None = None, collection: bool = False, og_image: str | None = None) -> str:
    url = f"{BASE}{path}"
    desc = clip(desc)
    crumbs_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{BASE}{p}"} for i, (n, p) in enumerate(crumbs)]}
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage" if collection or stories else "WebPage",
               "@id": url, "url": url, "name": title, "description": desc, "inLanguage": "en",
               "isPartOf": {"@type": "WebSite", "name": "Island Almanac", "url": f"{BASE}/"},
               "publisher": PUBLISHER, "about": ISLAND}
    if stories:
        page_ld["mainEntity"] = {"@type": "ItemList", "numberOfItems": len(stories), "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "item": it} for i, it in enumerate(stories)]}
    ld = [crumbs_ld, page_ld]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta name="twitter:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}{og_image or '/brand/og.png'}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:description" content="{esc(desc)}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link href="/brand/fonts/fonts.css" rel="stylesheet">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body>
<header><a class="brand" href="/"><img src="/favicon.svg" alt="Island Almanac" width="30" height="30"><span aria-hidden="true">Island Almanac</span></a>
<nav><a href="/on-this-day/">Every day</a><a href="/year/">By year</a><a href="/topics/">Topics</a><a href="/#calendar">Calendar</a><a href="/frame/">Frame a day</a></nav></header>
<main>
{body}
</main>
<script src="/brand/share.js?v={SHARE_V}" defer></script>
<div style="max-width:820px;margin:0 auto;padding:0 20px">{FOOTER}</div>
</body>
</html>
"""


# Topic hubs: every dated story (and undated fact) on one subject, oldest first.
# (slug, page title, short label, one-line description, pattern on the text, towns or None)
TOPICS = [
    ("lighthouses", "Martha's Vineyard Lighthouses", "Lighthouses",
     "Gay Head, Edgartown, East Chop, West Chop and Cape Poge lights: when they were built, moved and kept.",
     r"lighthouse|\b(?:gay head|edgartown|east chop|west chop|cape poge|aquinnah) light\b|light ?keeper|\bkeeper\b", None),
    ("whaling", "Martha's Vineyard Whaling History", "Whaling",
     "Vineyard captains, crews and whaleships, from Edgartown's whaling heyday to the last voyages.",
     r"whal(?:e ?ship|ing|eman|emen)|sperm oil|whaling|harpoon|charles w\. morgan", None),
    ("shipwrecks", "Martha's Vineyard Shipwrecks and Rescues", "Shipwrecks",
     "Wrecks, groundings and rescues in Vineyard Sound and off the island's shores.",
     r"wreck|aground|ran ashore|went ashore|driven ashore|drove .{0,40}ashore|run ashore|foundered|capsiz|surfmen|lifesav|onto the rocks|onto uncharted rocks|struck a reef|rammed|\bsunk\b|sank\b", None),
    ("jaws", "Jaws on Martha's Vineyard", "Jaws",
     "Filming Jaws on the Vineyard in 1974, and the island's long life as Amity.",
     r"\bjaws\b|spielberg|amity|bigger boat|scheider|mechanical shark", None),
    ("storms", "Martha's Vineyard Storms and Weather Records", "Storms & weather",
     "Hurricanes, nor'easters, blizzards and the island's record highs, lows and snowfalls.",
     r"hurricane|nor'?easter|\bgale\b|blizzard|\bstorm\b|snow|record (?:high|low)|degrees|°F|warmest|coldest|hottest", None),
    ("wampanoag", "Wampanoag History on Martha's Vineyard", "Wampanoag history",
     "The Wampanoag of Noepe: sachems, land, the Aquinnah tribe and its recognition.",
     r"wampanoag|sachem|aquinnah tribe|tribal|powwow|cranberry day|noepe|mittark|cheeshahteaumauk|native american", None),
    ("ferries", "Martha's Vineyard Ferries and Steamers", "Ferries & steamers",
     "Steamers and ferries to the island, from the first steamers to the Steamship Authority's fleet.",
     r"ferry|ferries|steamer|steamboat|steamship authority|\bthe islander\b|island home|iyanough", None),
    ("war", "Martha's Vineyard in Wartime", "Wartime",
     "The Revolution, the Civil War and the world wars as the island lived them.",
     r"revolution|british|grey'?s raid|civil war|union soldier|confederate|world war|d-day|v-e day|armistice|navy|air station|liberty pole", None),
    ("famous-visitors", "Famous Visitors to Martha's Vineyard", "Famous visitors",
     "Presidents, writers, artists and performers who came to the Vineyard, and the ones who stayed.",
     r"president (?:ulysses|chester arthur|franklin roosevelt|roosevelt|kennedy|nixon|clinton|obama)|former president|presidential visit"
     r"|vice president calvin coolidge|eleanor roosevelt|michelle obama|\bobamas\b|\bclintons\b|jacqueline kennedy|lindbergh"
     r"|frederick douglass|dorothy west|carly simon|james taylor|spike lee|george clinton|cagney|ted danson|princess diana"
     r"|king hussein|althea gibson|matthew henson|ethel waters|burleigh|paul robeson|clayton powell|thomas hart benton"
     r"|jackson pollock|mccullough|buchwald|john hersey|edward (?:w\. )?brooke|katharine cornell|alexander graham bell"
     r"|ray ellis|willy mason|huntington|suydam cutting|mailou jones|james walker tufts|edward rowe snow"
     r"|judy blume|mike wallace|scotty\" reston|leopold mannes|jessica b\. harris|eddie heywood|\bbeck\b", None),
    ("farms", "Martha's Vineyard Farms and Food", "Farms & food",
     "Sheep, cattle, grist mills and the Ag Fair: the island's farms, and what islanders have grown, caught and eaten.",
     r"\bfarms?\b|farmers?\b|agricultur|\bag fair|\bag hall|grange hall|sheep|oxen|cattle|\bcows?\b|dairy|creamery|cheese"
     r"|nancy luce|bantam|grist ?mill|\bold mill|\bmill (?:brook|privilege|site)|\bcorn\b|\bwool|satinet|\bhay\b|\bpig\b|\bpork"
     r"|cranberr|winery|vineyards closed|wine (?:festival|region)|\bbeer\b|\bwine\b|grocery|grain store|general store|\balley's"
     r"|fish market|fudge|restaurant|food historian|meat ball|scallop|quahog|oyster|lobster", None),
    ("edgartown", "Edgartown History", "Edgartown", "Stories from Edgartown.", None, {"Edgartown"}),
    ("chappaquiddick", "Chappaquiddick History", "Chappaquiddick",
     "Stories from Chappaquiddick, Edgartown's island across the harbor: Cape Poge, Wasque, Norton Point and the Chappy ferry.",
     r"chappaquiddick|\bchappy\b|cape poge|wasque|norton point|mytoi|dike bridge", {"Chappaquiddick"}),
    ("oak-bluffs", "Oak Bluffs History", "Oak Bluffs", "Stories from Oak Bluffs, once Cottage City.", None, {"Oak Bluffs"}),
    ("tisbury", "Tisbury and Vineyard Haven History", "Tisbury", "Stories from Tisbury and Vineyard Haven.", None, {"Tisbury", "Vineyard Haven"}),
    ("west-tisbury", "West Tisbury History", "West Tisbury", "Stories from West Tisbury.", None, {"West Tisbury"}),
    ("chilmark", "Chilmark History", "Chilmark", "Stories from Chilmark and Menemsha.", None, {"Chilmark", "Menemsha"}),
    ("aquinnah", "Aquinnah History", "Aquinnah", "Stories from Aquinnah, once Gay Head.", None, {"Aquinnah", "Gay Head"}),
]


# Stories a topic's pattern catches that aren't really about it.
# Undated facts to show first on a topic page (only 12 show). Each swaps places with the fact
# now at that position, so nothing leaves the almanac. Keys: topic slug -> {position: text start}.
TOPIC_FACT_PIN = {
    "chappaquiddick": {0: "In the late 1800s Dr. Frank Marshall", 3: "Chappy's first golf greens"},
}

EXCLUDE = {
    "whaling": r"whaling church|sankaty",
    "shipwrecks": r"drug store|went ashore and named|waterfront|hellcat|lifesaving station went into",
    "ferries": r"telegraph cable|snow closed the airport",
    "chappaquiddick": r"film festival",
    "famous-visitors": r"^[^.]*\bdied\b|lindbergh baby|chappaquiddick accident|naacp|blizzard|which puppy|red gate farm|parkland",
    "farms": (r"^[^.]*\bdied\b|wind farm|farm neck|farm pond|married|obama|lindbergh|mccullough|red gate|paris|pygmy|briers|film festival"
              r"|carly simon|christmas|\blens\b|windlass|privateer|\bsued\b|cow bay|heath hen|no nukes|nautilus|hurricane|bookstore"
              r"|swordfish|derby|wreck|aground|\bsank\b|\bsunk\b"),
    "edgartown": r"^(?!.*film festival).*(?:chappaquiddick|\bchappy\b|cape poge|wasque|norton point|mytoi|dike bridge)",   # Chappaquiddick has its own page
}


def build_topics(urls):
    shutil.rmtree(SITE / "topics", ignore_errors=True)
    cards = []
    for slug_, title, label, desc, pat, towns in TOPICS:
        rx = re.compile(pat, re.I) if pat else None
        ex = re.compile(EXCLUDE[slug_], re.I) if slug_ in EXCLUDE else None
        hit = (lambda t, town: (bool(rx and rx.search(t)) or bool(towns and town in towns)) and not (ex and ex.search(t)))
        dated = sorted([(y, m, d, t, town, key, art) for m, d, y, t, town, art, key, *_ in DATED
                        if (m, d, y) not in SOMBER and hit(t, town)])
        facts = [(t, town, key) for t, town, art, key, *_ in FACTS if hit(t, town)]
        for pos, start in TOPIC_FACT_PIN.get(slug_, {}).items():
            i = next((n for n, f in enumerate(facts) if f[0].startswith(start)), None)
            if i is not None and pos < len(facts):
                facts[pos], facts[i] = facts[i], facts[pos]
        if len(dated) < 3:
            continue
        items = "".join(story_card(y, m, d, t, town, key, a_) for y, m, d, t, town, key, a_ in dated)
        more = ""
        if facts:
            more = "<h2>More about it</h2><ul class=\"facts\">" + "".join(
                f'<li>{esc(t)}<div class="src">Source: {src_link(k)}</div></li>' for t, town, k in facts[:12]) + "</ul>"
        lede = f"{desc} {len(dated)} dated moments, from {dated[0][0]} to {dated[-1][0]}."
        body = (f'<p class="kick">Martha\'s Vineyard history</p><h1>{esc(title)}</h1><p class="lede">{esc(lede)}</p>'
                f'<ol class="cards">{items}</ol>{more}'
                f'<a class="cta" href="/topics/">More island topics</a>')
        path = f"/topics/{slug_}/"
        out = SITE / "topics" / slug_ / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        n_f = facts_n(len(dated))
        head = f"{title}: {n_f}" if "History" in title else f"{title}: History and {n_f}"
        seo_desc = (f"{title}: {len(dated)} dated facts from island history, {dated[0][0]} to {dated[-1][0]}, "
                    f"with sources. {desc}")
        out.write_text(page(path, seo_title(f"{head} · Island Almanac", head, f"{title}: {n_f}"), seo_desc, body,
                            [("Island Almanac", "/"), ("Topics", "/topics/"), (label, path)],
                            stories=[story(y, m, d, t, town, key) for y, m, d, t, town, key, _a in dated]))
        urls.append((f"{BASE}{path}", "0.7"))
        cards.append(f'<li><a href="{path}">{esc(label)}</a><div class="where">{esc(desc)} {len(dated)} moments.</div></li>')
    body = ('<p class="kick">Martha\'s Vineyard history</p><h1>Topics</h1>'
            '<p class="lede">Island history gathered by subject and by town, each as a timeline with sources.</p>'
            f'<ul class="events">{"".join(cards)}</ul>')
    (SITE / "topics" / "index.html").write_text(page("/topics/", "Martha's Vineyard History by Topic · Island Almanac",
        "Martha's Vineyard history by subject: lighthouses, whaling, shipwrecks, Jaws, storms, Wampanoag history, ferries, wartime, famous visitors, farms and food, and each town.",
        body, [("Island Almanac", "/"), ("Topics", "/topics/")], collection=True))
    urls.append((f"{BASE}/topics/", "0.8"))
    return len(cards)


def build():
    sync_footer()
    for sub in ("on-this-day", "year", "share"):
        shutil.rmtree(SITE / sub, ignore_errors=True)
    from tools.build_share import build as build_share
    build_share(SITE)
    by_day = defaultdict(list)
    for m, d, y, t, town, art, key, *_ in DATED:
        if (m, d, y) not in SOMBER or any((m, d, y) == s[:3] and t.startswith(s[3]) for s in DAYPAGE_SOMBER):
            by_day[(m, d)].append((y, t, town, key, art))      # chosen somber stories show, without a Frame link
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
            items = "\n".join(story_card(y, m, d, t, town, k, a_, with_date=False, somber=(m, d, y) in SOMBER)
                              for y, t, town, k, a_ in evs)
            gentle = [ev for ev in evs if (m, d, ev[0]) not in SOMBER] or evs
            listing = f'<ol class="cards">{items}</ol>'
            frame_year = max(y for y, *_ in gentle)
            desc = (f"{facts_n(len(evs)).lower()} from Martha's Vineyard history on {name}, {span}. {gentle[-1][1]}"
                    if len(evs) > 1 else f"What happened on Martha's Vineyard on {name}? {gentle[-1][1]}")
            day_title = seo_title(f"{name} in Martha's Vineyard History: {facts_n(len(evs))} · Island Almanac",
                                  f"{name} in Martha's Vineyard History: {facts_n(len(evs))}")
        else:
            lede = f"No dated event from Martha's Vineyard history is on record for {name} yet."
            listing = '<p>Know a story for this date? <a href="https://www.instagram.com/island_almanac/">Send it on Instagram</a>.</p>'
            frame_year = 1990
            desc = f"Martha's Vineyard on {name}: Edgartown weather records and island history from Island Almanac."
            day_title = f"{name} in Martha's Vineyard History · Island Almanac"
        rec_html = ("<div class=\"box\"><strong>Edgartown weather on " + esc(name) + "</strong><ul>"
                    + "".join(f"<li>{esc(r)}</li>" for r in recs) + "</ul></div>") if recs else ""
        sun_html = daylight(m, d, name)
        pm, pd = days[i - 1]
        nm, nd = days[(i + 1) % len(days)]
        near = []
        for k in (-2, -1, 1, 2):
            qm, qd = days[(i + k) % len(days)]
            qe = sorted(ev for ev in by_day.get((qm, qd), []) if (qm, qd, ev[0]) not in SOMBER)
            if qe:
                yy, tt = qe[-1][0], qe[-1][1]
                near.append(f'<li><a href="/on-this-day/{slug(qm, qd)}/">{MONTHS[qm - 1]} {qd}, {yy}</a>: {esc(clip(tt, 120))}</li>')
        near_html = (f'<h2>Around {esc(name)} in island history</h2><ul class="facts">{"".join(near)}</ul>') if near else ""
        tops = {}
        for y, t, town, k, _a in evs:
            for sl, lb in topics_for(t, town):
                tops[sl] = lb
        top_html = ('<p class="where">More on ' + ", ".join(f'<a href="/topics/{sl}/">{esc(lb)}</a>' for sl, lb in tops.items())
                    + "</p>") if tops else ""
        md = f"{m:02d}-{d:02d}"
        share_text = f"{name} on Martha's Vineyard, from @island_almanac"
        # Each story card has its own Share; the day-wide button only stays where a date has no cards.
        share_html = ((f'<div class="share"><button type="button" data-share data-img="/share/{md}-story.jpg" '
                       f'data-text="{esc(share_text)}">Share this day</button></div>') if not evs else "")
        share_html += ('<p class="follow">A new island story every day on Instagram: '
                       '<a href="https://www.instagram.com/island_almanac/">follow @island_almanac</a></p>')
        body = f"""<p class="kick">On this day on Martha's Vineyard</p>
<h1>{esc(name)}</h1>
<p class="lede">{esc(lede)}</p>
{listing}
{share_html}
{top_html}
{rec_html}
{sun_html}
{near_html}
<div class="pn"><a href="/on-this-day/{slug(pm, pd)}/">← {MONTHS[pm - 1]} {pd}</a><a href="/on-this-day/#{MONTHS[m - 1].lower()}">All of {MONTHS[m - 1]}</a><a href="/on-this-day/{slug(nm, nd)}/">{MONTHS[nm - 1]} {nd} →</a></div>"""
        path = f"/on-this-day/{slug(m, d)}/"
        out = SITE / path.strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(path, day_title, desc, body,
                            [("Island Almanac", "/"), ("On this day", "/on-this-day/"), (name, path)],
                            stories=[story(y, m, d, t, town, k) for y, t, town, k, _a in evs],
                            og_image=f"/share/{m:02d}-{d:02d}.jpg"))
        urls.append((f"{BASE}{path}", "0.7" if evs else "0.4"))

    # Index of every day: one row per date with the website's lead story (gentle on somber days, from data.json).
    site_days = json.loads((SITE / "data.json").read_text()).get("days", {})
    plan = json.loads((ROOT / "islandmorning/almanac_data/calendar_plan.json").read_text())["months"]
    pills = "".join(f'<a href="#{n.lower()}">{n[:3]}</a>' for n in MONTHS)
    months_html = ""
    for mi, mname in enumerate(MONTHS, 1):
        pm_ = plan[mi - 1]
        bg = "#FFF8EC" if pm_["bg"].upper() == "#FAEEDA" else pm_["bg"]
        rows = ""
        for m, d in days:
            if m != mi:
                continue
            v = site_days.get(f"{m:02d}-{d:02d}", {})
            when = v.get("big", "") if v.get("kind") == "dated" else ("Weather" if v.get("kind") == "weather" else "Island fact")
            rows += (f'<li id="d{m:02d}{d:02d}"><a href="/on-this-day/{slug(m, d)}/"><span class="n">{d}</span>'
                     f'<span class="y">{esc(when)}</span><span class="t">{esc(v.get("text", ""))}</span></a></li>')
        months_html += (f'<section id="{mname.lower()}"><div class="mh" style="background:{bg};color:{pm_["fg"]}">'
                        f'<img src="/brand/icons/m{mi:02d}.svg" alt="" width="64" height="64" loading="lazy">'
                        f'<div><h2>{mname}</h2><p>{esc(pm_["subject"])}, this month on the <a href="/#calendar">wall calendar</a></p></div></div>'
                        f'<ol class="sl">{rows}</ol></section>')
    body = f"""<p class="kick">Martha's Vineyard history</p><h1>On this day</h1>
<p class="lede">Every day of the year has its island story, from the 1600s to today. Pick a month, then a day.</p>
<nav class="mbar" aria-label="Months">{pills}</nav>
<div class="otd">{months_html}</div>
<script>(function(){{var p={{}};new Intl.DateTimeFormat("en-US",{{timeZone:"America/New_York",month:"2-digit",day:"2-digit"}}).formatToParts(new Date()).forEach(function(x){{p[x.type]=x.value}});
var li=document.getElementById("d"+p.month+p.day);if(li){{li.classList.add("today");li.querySelector(".y").insertAdjacentHTML("afterbegin","<b>Today</b> ")}}
var pills=document.querySelectorAll(".mbar a"),secs=document.querySelectorAll(".otd section"),cur=-1;
function mark(){{var i=0;for(var k=0;k<secs.length;k++)if(secs[k].getBoundingClientRect().top<120)i=k;if(i!==cur){{if(cur>=0)pills[cur].classList.remove("on");pills[i].classList.add("on");cur=i;
if(pills[i].scrollIntoView&&innerWidth<=600)pills[i].parentNode.scrollLeft=pills[i].offsetLeft-20}}}}
addEventListener("scroll",mark,{{passive:true}});mark()}})()</script>"""
    (SITE / "on-this-day").mkdir(exist_ok=True)
    (SITE / "on-this-day" / "index.html").write_text(page(
        "/on-this-day/", "On This Day in Martha's Vineyard History · Island Almanac",
        "Every day of the year in Martha's Vineyard history: dated island events, sources and Edgartown weather records.",
        body, [("Island Almanac", "/"), ("On this day", "/on-this-day/")], collection=True))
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
        around = []
        for yy in years[max(0, k - 3):k] + years[k + 1:k + 4]:
            e0 = sorted(by_year[yy], key=lambda e: (e[0] or 13, e[1] or 0))[0]
            around.append(f'<li><a href="/year/{yy}/">{yy}</a>: {esc(clip(e0[2], 120))}</li>')
        around_html = f'<h2>Nearby years</h2><ul class="facts">{"".join(around)}</ul>' if around else ""
        frame = f'<a class="cta" href="/frame/#print-{y}-{dated[0][0]:02d}-{dated[0][1]:02d}">Frame a day from {y}</a>' if dated and y >= 1600 else ""
        body = f"""<p class="kick">Martha's Vineyard history</p><h1>{y}</h1>
<p class="lede">What happened on the island in {y}.</p>
<ol class="events">{''.join(items)}</ol>
{frame}
{around_html}
<div class="pn">{f'<a href="/year/{prev_y}/">← {prev_y}</a>' if prev_y else '<span></span>'}<a href="/year/">All years</a>{f'<a href="/year/{next_y}/">{next_y} →</a>' if next_y else '<span></span>'}</div>"""
        path = f"/year/{y}/"
        out = SITE / "year" / str(y) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(path, seo_title(f"{y} in Martha's Vineyard History: {facts_n(len(evs))} · Island Almanac",
                                            f"{y} in Martha's Vineyard History: {facts_n(len(evs))}"),
                            f"{facts_n(len(evs)).lower()} from Martha's Vineyard history in {y}: {evs[0][2]}", body,
                            [("Island Almanac", "/"), ("By year", "/year/"), (str(y), path)],
                            stories=[story(y, m, d, t, town) for m, d, t, town in evs]))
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
        [("Island Almanac", "/"), ("By year", "/year/")], collection=True))
    urls.append((f"{BASE}/year/", "0.8"))

    n_topics = build_topics(urls)
    # drawings for the story cards, and a share picture for every story card
    shutil.rmtree(SITE / "art", ignore_errors=True)
    (SITE / "art").mkdir()
    from islandmorning import art as _art
    for a_ in ARTS:
        (SITE / "art" / f"{a_}.svg").write_text(_art.svg(a_))
    from tools.build_share import story as share_story
    (SITE / "share" / "s").mkdir(parents=True, exist_ok=True)
    for sid, (e, m, d) in SHARE_STORIES.items():
        share_story(e, m, d).save(SITE / "share" / "s" / f"{sid}.jpg", quality=84)
    urls.append((f"{BASE}/frame/", "0.7"))
    urls.append((f"{BASE}/tides/", "0.8"))
    from tools.build_tides import build_tides
    build_tides(SITE, page, esc, urls, BASE)
    from tools.build_legal import build_legal
    build_legal(SITE, page, urls, BASE)
    from tools.build_thursday import build_thursday
    build_thursday(SITE, page, esc, urls, BASE)
    lastmod = page_dates([u for u, _p in urls])
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{u}</loc><lastmod>{lastmod[u]}</lastmod></url>" for u, _p in urls]
    sm.append("</urlset>")
    (SITE / "sitemap.xml").write_text("\n".join(sm) + "\n")
    (SITE / "404.html").write_text(page("/404.html", "Page not found · Island Almanac",
        "This page isn't here. Look up any date in Martha's Vineyard history instead.",
        '<p class="kick">Page not found</p><h1>Lost in the fog</h1><p class="lede">That page isn\'t here. '
        'Try a date, a year or a topic instead.</p><a class="cta" href="/">Look up a date</a>'
        '<p><a href="/on-this-day/">Every day of the year</a> · <a href="/year/">By year</a> · '
        '<a href="/topics/">Topics</a></p>', [("Island Almanac", "/")]).replace(
        '<link rel="canonical" href="https://islandalmanac.com/404.html">', '<meta name="robots" content="noindex">'))
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /history/\n\nSitemap: {BASE}/sitemap.xml\n")
    print(f"wrote {len(days)} day pages, {len(years)} year pages, {n_topics} topic pages, sitemap with {len(urls)} urls")


def fingerprint(url: str) -> str:
    """A hash of what a page says, leaving out the parts every build rewrites (footer year, script versions)."""
    import hashlib
    rel = url[len(BASE):].strip("/")
    f = SITE / rel / "index.html" if rel and not rel.endswith(".html") else SITE / (rel or "index.html")
    t = f.read_text()
    m = re.search(r"<main>(.*?)</main>", t, re.S)
    t = m.group(1) if m else re.sub(r"<!--sitefoot-->.*?<!--/sitefoot-->", "", t, flags=re.S)
    t = re.sub(r"\?v=[\w.-]+", "", t)
    return hashlib.sha256(" ".join(t.split()).encode()).hexdigest()[:16]


def page_dates(page_urls: list[str]) -> dict[str, str]:
    """Each page's last real change, for the sitemap, and the list of changed pages for IndexNow.

    Compares this build with pagestate.json on the live site: a page keeps its old date unless its
    content changed, so the daily rebuild doesn't make every page look new."""
    import urllib.request
    from zoneinfo import ZoneInfo
    today = dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    try:
        with urllib.request.urlopen(f"{BASE}/pagestate.json", timeout=20) as r:
            prev = json.loads(r.read())
    except Exception as e:  # noqa: BLE001  first run, or the site is unreachable: treat every page as new
        print(f"pagestate: no previous state ({e}); every page counts as changed")
        prev = {}
    state, changed = {}, []
    for u in page_urls:
        h = fingerprint(u)
        old = prev.get(u)
        if old and old.get("h") == h:
            state[u] = old
        else:
            state[u] = {"h": h, "d": today}
            changed.append(u)
    (SITE / "pagestate.json").write_text(json.dumps(state, separators=(",", ":"), sort_keys=True))
    (ROOT / ".indexnow-urls.txt").write_text("\n".join(changed) + ("\n" if changed else ""))
    print(f"pagestate: {len(changed)} of {len(page_urls)} pages changed since the last deploy")
    return {u: v["d"] for u, v in state.items()}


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
