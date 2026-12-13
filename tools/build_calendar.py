"""Build islandmorning/almanac_data/calendar.csv: one entry for every day of the year.

Dated events go on their own day. WEATHER_SHARE can set aside part of the year
for "weather" days filled at post time from Edgartown's NOAA records; it is 0 now
(all island facts), and weather days only appear if the fact pool runs short. Every other day gets an undated island fact, varying the drawing and town
so neighbors don't repeat. Facts beyond what the year needs are kept as spares.

Re-run after adding to events.py:  python tools/build_calendar.py
"""
import csv
import datetime as dt
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from islandmorning.almanac_data.events import DATED, FACTS, SOMBER, SOURCES  # noqa: E402

OUT = ROOT / "islandmorning" / "almanac_data" / "calendar.csv"
days = [dt.date(2028, 1, 1) + dt.timedelta(d) for d in range(366)]      # 2028 is a leap year

dated = {}
for m, d, y, text, town, art, src in DATED:
    dated.setdefault((m, d), []).append((y, text, town, art, src))

gaps = [day for day in days if (day.month, day.day) not in dated]
rng = random.Random(1602)                      # fixed seed: same calendar every build

# Days already posted keep their entry, so nothing that went out repeats later in the year.
LOCKED = {"12-06", "12-07", "12-08", "12-09", "12-10", "12-11", "12-12", "12-13"}
kept = {}
if OUT.exists():
    with OUT.open() as f:
        for r in csv.DictReader(f):
            if r["date"] in LOCKED:
                kept[r["date"]] = r
kept_text = {r["text"] for r in kept.values()}

pool = [f for f in FACTS if f[0] not in kept_text]
rng.shuffle(pool)
# Best first: island sources (Gazette, MV Times, museum) before Wikipedia, and facts
# tied to a specific year before general ones. The rest become the spares.
def _rank(f):
    wiki = SOURCES.get(f[3], ('',))[0].startswith('Wikipedia')
    has_year = bool(re.search(r"\b1[6-9]\d\d\b|\b20[0-2]\d\b", f[0]))
    return (wiki, not has_year)
pool.sort(key=_rank)
gaps = [day for day in gaps if day.strftime("%m-%d") not in kept]

WEATHER_SHARE = 0.0
n_gap = len(gaps)
n_weather = max(round(len(days) * WEATHER_SHARE), n_gap - len(pool))
weather_idx = {int((k + 0.5) * n_gap / n_weather) for k in range(n_weather)} if n_weather else set()

rows, last_art, last_town = {}, None, None
for i, day in enumerate(gaps):
    if i in weather_idx or not pool:
        rows[day] = ("weather", "", "", "Edgartown", "thermometer", "noaa")
        continue
    pick = next((f for f in pool if f[2] != last_art and f[1] != last_town), pool[0])
    pool.remove(pick)
    text, town, art, src = pick
    rows[day] = ("fact", "", text, town, art, src)
    last_art, last_town = art, town

# A record reading (coldest, warmest, inches of snow...) gives way to a history story from the same
# day when there is one; named storms stay. The records still show on the website's day pages.
RECORD = re.compile(r"\b(coldest|warmest|hottest|wettest|snowiest|driest|degrees|below zero|inches of (snow|rain))\b", re.I)
WEATHERY = re.compile(r"\b(snow|blizzard|hurricane|storm|gale|nor.?easter|coldest|warmest|hottest|wettest|snowiest|degrees|below zero|rain|cyclone|tropical)\b", re.I)
for (m, d), items in dated.items():
    first = items[0]
    if RECORD.search(first[1]):
        alt = [it for it in items if not WEATHERY.search(it[1]) and (m, d, it[0]) not in SOMBER]
        if alt:
            first = alt[0]
    y, text, town, art, src = first
    if f"{m:02d}-{d:02d}" not in kept:
        rows[dt.date(2028, m, d)] = ("dated", y, text, town, art, src)

with OUT.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "kind", "year", "text", "town", "art", "source", "url"])
    for day in days:
        if day.strftime("%m-%d") in kept:
            r = kept[day.strftime("%m-%d")]
            w.writerow([r[k] for k in ("date", "kind", "year", "text", "town", "art", "source", "url")])
            continue
        kind, y, text, town, art, src = rows[day]
        name, url = SOURCES.get(src, ("NOAA / Northeast Regional Climate Center", "https://www.rcc-acis.org/"))
        w.writerow([day.strftime("%m-%d"), kind, y, text, town, art, name, url])

counts = {k: sum(1 for r in rows.values() if r[0] == k) + sum(1 for r in kept.values() if r["kind"] == k) for k in ("dated", "fact", "weather")}
print(f"wrote {OUT.relative_to(ROOT)}: {counts}, spare facts: {len(pool)}")
