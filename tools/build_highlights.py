"""Instagram Story Highlights for @island_almanac: Start here, Towns, Topics.

  python tools/build_highlights.py [out_dir]

Writes 1080x1920 Story slides (kept inside Instagram's safe area) and 1080x1080
Highlight covers. Town and topic slides show a handful of stories spread across the
centuries, picked the same way the site's topic pages pick theirs (no somber stories).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from islandmorning import art  # noqa: E402
from islandmorning.almanac_data.events import DATED, is_somber  # noqa: E402
from build_share import font, rgb, mix, wrap, tracked, tracked_len, story, MONTHS  # noqa: E402
from build_pages import TOPICS, EXCLUDE  # noqa: E402

NAVY, SAND, ACCENT = "#042C53", "#FAEEDA", "#EF9F27"
W, H, TOP, BOT, M = 1080, 1920, 250, 1670, 96

TOWNS = [("edgartown", "edgartownlight"), ("oak-bluffs", "gingerbread"), ("tisbury", "vhharbor"),
         ("west-tisbury", "fair"), ("chilmark", "menemsha"), ("aquinnah", "gayhead"),
         ("chappaquiddick", "chappyferry")]
SUBJECTS = [("whaling", "whale"), ("shipwrecks", "ship"), ("wampanoag", "cliffs"), ("ferries", "ferry")]
# Their own Highlights: an overview slide, then one story per slide.
SERIES = {
    "jaws": ("fin", "#0E4A54", "#F3EFE4", [(1974, "Cameras started", "edgartownlight"), (1974, "Bruce, the mechanical shark", "fin"),
                     (1974, "bigger boat", "menemsha"), (1974, "Jaws wrapped", "sailboat"),
                     (1975, "Jaws opened", "newspaper"), (2025, "Jaws at 50 with", "ship")]),
    "lighthouses": ("lighthouse", "#DCEBF5", NAVY, [(1799, "lit the lamp", "gayhead"), (1817, "West Chop Light was lit", "lighthouse"),
                                   (1828, "Keeper Jeremiah Pease", "edgartownlight"), (1856, "Paris-shown", "lens"),
                                   (1938, "301 to 0", "edgartownlight"), (2015, "finished its move", "gayhead")]),
}
SKIP = re.compile(r"\b(died|dies|death|killed|drown|funeral|obituar|buried|murder)", re.I)
INFO = {t[0]: t for t in TOPICS}

# Hand-picked: the stories that best show what each town or topic is about (year, words in the story).
PICKS = {
    "edgartown": [(1828, "Keeper Jeremiah Pease"), (1846, "first Vineyard Gazette"), (1933, "Roosevelt sailed"),
                  (1974, "Jaws wrapped")],
    "oak-bluffs": [(1835, "first camp meeting"), (1869, "first Illumination"), (1966, "Edward Brooke"),
                   (1987, "Flying Horses Carousel was named")],
    "tisbury": [(1778, "British fleet under Gen"), (1817, "West Chop Light was lit"), (1871, "official name"),
                (1950, "3,400 people")],
    "west-tisbury": [(1858, "first Agricultural Fair"), (1932, "Booming Ben"), (1995, "James Taylor"),
                     (2009, "Alley's")],
    "chilmark": [(1883, "Alexander Graham Bell"), (1941, "Roosevelt secretly"), (1974, "bigger boat"),
                 (2020, "Sentinel")],
    "aquinnah": [(1799, "lit the lamp"), (1930, "first powwow"), (1987, "won federal recognition"),
                 (2015, "finished its move")],
    "chappaquiddick": [(1801, "Congress approved a lighthouse at Cape Poge"), (1948, "Foster B. Silva"),
                       (1961, "President Kennedy"), (1997, "helicopter")],
    "whaling": [(1816, "Apollo"), (1842, "Melville"), (1902, "white sperm whale"), (2014, "Charles W. Morgan sailed")],
    "lighthouses": [(1799, "Skiff was appointed"), (1856, "Paris-shown"), (1938, "301 to 0"), (2015, "finished its move")],
    "shipwrecks": [(1898, "rescued 19 men"), (1918, "German submarine"), (1924, "Wanderer"), (1992, "Queen Elizabeth 2")],
    "wampanoag": [(1870, "every officer was Wampanoag"), (1930, "first powwow"), (1987, "won federal recognition"),
                  (2010, "MacArthur")],
    "ferries": [(1948, "created the Steamship Authority"), (1950, "3,400 people"), (1988, "last steamboat"),
                (2007, "Island Home made")],
    "jaws": [(1974, "Cameras started"), (1974, "bigger boat"), (1975, "Jaws opened"), (2025, "Jaws at 50 with")],
}


def stories(slug: str) -> list[tuple]:
    _s, _title, _label, _desc, pat, towns = INFO[slug]
    rx = re.compile(pat, re.I) if pat else None
    ex = re.compile(EXCLUDE[slug], re.I) if slug in EXCLUDE else None
    return sorted((y, m, d, t) for m, d, y, t, town, a, key, *_ in DATED
                  if not is_somber(m, d, y, t) and ((rx and rx.search(t)) or (towns and town in towns))
                  and not (ex and ex.search(t)))


def pick(rows: list[tuple], n: int = 4) -> list[tuple]:
    """n stories spread from the earliest to the latest, skipping deaths and long ones."""
    ok = [r for r in rows if r[0] >= 1600 and not SKIP.search(r[3]) and 40 <= len(r[3]) <= 128] or rows
    if len(ok) <= n:
        return ok
    out, used = [], set()
    for i in range(n):
        j = round(i * (len(ok) - 1) / (n - 1))
        while j in used or (out and ok[j][0] == out[-1][0]):
            j = min(j + 1, len(ok) - 1)
            if j == len(ok) - 1:
                break
        used.add(j)
        out.append(ok[j])
    return out


def canvas(bg):
    img = Image.new("RGB", (W, H), rgb(bg))
    return img, ImageDraw.Draw(img)


def centered(dr, y, text, f, fill):
    dr.text(((W - dr.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)


def pill(dr, y, text, bg, fg, size=34):
    f = font("sans-sb", size)
    w = dr.textlength(text, font=f)
    x = (W - w) / 2 - 36
    dr.rounded_rectangle([x, y, x + w + 72, y + 76], radius=38, fill=rgb(fg))
    dr.text((x + 36, y + 16), text, font=f, fill=rgb(bg))


def drawing(img, name, cx, cy, r, bg, fg):
    dr = ImageDraw.Draw(img)
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mix(bg, fg, .07))
    a = art.image(name, int(r * 1.55), navy=fg, accent=ACCENT)
    img.paste(a, (cx - a.width // 2, cy - a.height // 2), a)


def digest(group: str, idx: int, total: int, slug: str, name: str, bg: str, fg: str, listing: bool = True) -> Image.Image:
    _s, _title, label, desc, _p, _t = INFO[slug]
    rows = stories(slug)
    img, dr = canvas(bg)
    soft, rule = mix(fg, bg, .38), mix(fg, bg, .8)
    y = TOP + 10
    t = f"{group.upper()} · {idx} OF {total}"
    tracked(dr, ((W - tracked_len(dr, t, font("sans-sb", 26), 5)) / 2, y), t, font("sans-sb", 26), soft, 5)
    drawing(img, name, W // 2, y + 70 + 120, 120, bg, fg)
    y += 70 + 240 + 40
    centered(dr, y, label, font("serif-md", 92 if len(label) <= 12 else 72), rgb(fg))
    y += 120
    yrs = [r[0] for r in rows if r[0] >= 1600]
    sub = f"{len(rows)} stories, {yrs[0]} to {yrs[-1]}"
    centered(dr, y, sub, font("sans-md", 30), soft)
    y += 74
    if not listing:                   # a title slide for its own Highlight
        y += 40
        for ln in wrap(dr, desc, font("serif", 44), W - 2 * M - 40)[:4]:
            centered(dr, y, ln, font("serif", 44), rgb(fg))
            y += 62
        y += 50
        centered(dr, y, "Tap through for the highlights  →", font("sans-md", 30), soft)
        pill(dr, BOT - 150, f"islandalmanac.com/topics/{slug}", bg, fg, 30)
        centered(dr, BOT - 50, "Every story, with sources", font("sans-md", 26), soft)
        return img
    chosen = [next(r for r in rows if r[0] == yr and w in r[3]) for yr, w in PICKS[slug]] if slug in PICKS else pick(rows)
    for yr, m, d, text in chosen:
        dr.line([(M, y), (W - M, y)], fill=rule, width=2)
        y += 26
        dr.text((M, y), str(yr), font=font("serif-md", 46), fill=rgb(fg))
        f = font("serif", 32)
        lines = wrap(dr, text, f, W - 2 * M - 170)[:4]
        for k, ln in enumerate(lines):
            dr.text((M + 170, y + 6 + k * 44), ln, font=f, fill=rgb(fg))
        y += max(64, 12 + 44 * len(lines)) + 18
    y = max(y + 20, BOT - 150)
    pill(dr, y, f"islandalmanac.com/topics/{slug}", bg, fg, 30)
    centered(dr, y + 100, "Every story, with sources", font("sans-md", 26), soft)
    return img


def title_slide(slug: str, name: str, total: int, bg: str = NAVY, fg: str = SAND) -> Image.Image:
    _s, _title, label, desc, _p, _t = INFO[slug]
    rows = stories(slug)
    img, dr = canvas(bg)
    soft = mix(fg, bg, .35)
    y = TOP + 60
    t = "ISLAND ALMANAC · MARTHA'S VINEYARD"
    tracked(dr, ((W - tracked_len(dr, t, font("sans-sb", 26), 5)) / 2, y), t, font("sans-sb", 26), soft, 5)
    drawing(img, name, W // 2, y + 90 + 230, 230, bg, fg)
    y += 90 + 460 + 70
    centered(dr, y, label, font("serif-md", 140), rgb(fg))
    y += 185
    yrs = [r[0] for r in rows if r[0] >= 1600]
    centered(dr, y, f"{len(rows)} stories, {yrs[0]} to {yrs[-1]}", font("sans-md", 32), soft)
    y += 90
    for ln in wrap(dr, desc, font("serif", 46), W - 2 * M - 40)[:4]:
        centered(dr, y, ln, font("serif", 46), rgb(fg))
        y += 64
    pill(dr, BOT - 170, f"islandalmanac.com/topics/{slug}", bg, fg, 32)
    centered(dr, BOT - 70, f"Tap through for {total - 1} favorites  →", font("sans-md", 28), soft)
    return img


def series(slug: str, name: str, bg: str, fg: str, picks) -> list[Image.Image]:
    """Overview slide plus one full-screen story per pick, in the series colors."""
    _s, _title, label, _desc, pat, towns = INFO[slug]
    out = [title_slide(slug, name, len(picks) + 1, bg, fg)]
    pal = {"bg": bg, "fg": fg, "soft": mix(fg, bg, .35)}
    pal["soft"] = "#%02x%02x%02x" % pal["soft"]
    for i, (yr, w, art_name) in enumerate(picks, 2):
        m, d, y, t, *_ = next(r for r in DATED if r[2] == yr and w in r[3])
        e = {"kind": "dated", "big": str(y), "text": t, "art": art_name,
             "kick": f"{label.upper()} · {MONTHS[m - 1].upper()} {d}"}
        out.append(story(e, m, d, pal))
    return out


def start_slides() -> list[Image.Image]:
    years = [y for m, d, y, t, *_ in DATED if not is_somber(m, d, y, t)]
    n = len(years)
    out = []
    # 1: welcome
    img, dr = canvas(NAVY)
    seal = art.seal(420, ring=True, navy=NAVY, sand=SAND, accent=ACCENT)
    img.paste(seal, ((W - seal.width) // 2, TOP + 120), seal)
    y = TOP + 120 + seal.height + 90
    centered(dr, y, "Island Almanac", font("serif-md", 100), rgb(SAND))
    y += 150
    for ln in ["A Martha's Vineyard story", "for every day of the year."]:
        centered(dr, y, ln, font("serif", 50), rgb(SAND))
        y += 68
    y += 50
    centered(dr, y, "A new story every day", font("sans-md", 32), mix(SAND, NAVY, .35))
    out.append(img)
    # 2: what's inside
    img, dr = canvas(SAND)
    soft = mix(NAVY, SAND, .38)
    y = TOP + 40
    t = "WHAT'S INSIDE"
    tracked(dr, ((W - tracked_len(dr, t, font("sans-sb", 28), 5)) / 2, y), t, font("sans-sb", 28), soft, 5)
    y += 100
    for big, small in [(f"{n // 100 * 100:,}+", "dated stories"), ("366", "days, leap day too"),
                       ("400", "years of island history")]:
        centered(dr, y, big, font("serif-md", 150), rgb(NAVY))
        y += 175
        centered(dr, y, small, font("sans-md", 34), soft)
        y += 110
    drawing(img, "island", W // 2, y + 150, 140, SAND, NAVY)
    y += 340
    centered(dr, y, "Six towns · Chappy · whaling · lighthouses", font("serif", 36), rgb(NAVY))
    centered(dr, y + 52, "shipwrecks · Wampanoag history · Jaws", font("serif", 36), rgb(NAVY))
    out.append(img)
    # 3: birthday lookup
    img, dr = canvas(NAVY)
    y = TOP + 60
    drawing(img, "book", W // 2, y + 200, 200, NAVY, SAND)
    y += 470
    for ln in ["What happened on", "the island on", "your birthday?"]:
        centered(dr, y, ln, font("serif-md", 88), rgb(SAND))
        y += 112
    y += 40
    centered(dr, y, "Look up any day of the year,", font("serif", 40), mix(SAND, NAVY, .25))
    centered(dr, y + 56, "then share it.", font("serif", 40), mix(SAND, NAVY, .25))
    pill(dr, BOT - 170, "islandalmanac.com", NAVY, SAND, 40)
    out.append(img)
    return out


def cover(kind: str) -> Image.Image:
    img = Image.new("RGB", (1080, 1080), rgb(SAND))
    if kind == "start":
        s = art.seal(760, ring=False, navy=NAVY, sand=SAND, accent=ACCENT)
        img.paste(s, ((1080 - s.width) // 2, (1080 - s.height) // 2), s)
    else:
        a = art.image({"towns": "saltbox", "topics": "compass", "jaws": "fin", "lighthouses": "lighthouse"}[kind],
                      640, navy=NAVY, accent=ACCENT)
        img.paste(a, ((1080 - a.width) // 2, (1080 - a.height) // 2), a)
    return img


def build(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for kind in ("start", "towns", "topics", "jaws", "lighthouses"):
        cover(kind).save(out / f"cover-{kind}.jpg", quality=92)
    for i, im in enumerate(start_slides(), 1):
        im.save(out / f"start-{i}.jpg", quality=90)
    for i, (slug, name) in enumerate(TOWNS, 1):
        digest("Towns", i, len(TOWNS), slug, name, SAND, NAVY).save(out / f"towns-{i}-{slug}.jpg", quality=90)
    for i, (slug, name) in enumerate(SUBJECTS, 1):
        digest("Topics", i, len(SUBJECTS), slug, name, NAVY, SAND).save(out / f"topics-{i}-{slug}.jpg", quality=90)
    for slug, (name, bg, fg, picks) in SERIES.items():
        for i, im in enumerate(series(slug, name, bg, fg, picks), 1):
            im.save(out / f"{slug}-{i}.jpg", quality=90)
    return sorted(out.iterdir())


if __name__ == "__main__":
    for p in build(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "out" / "highlights")):
        print(p)
