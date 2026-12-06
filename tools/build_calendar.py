"""Build islandmorning/almanac_data/calendar.csv: one entry for every day of the year.

Dated events go on their own day. Undated island facts are spread evenly over the
remaining days, varying the drawing and town so neighbors don't repeat. Days left
over become "weather" days, filled at post time from Edgartown's NOAA records.

Re-run after adding to events.py:  python tools/build_calendar.py
"""
import csv
import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from islandmorning.almanac_data.events import DATED, FACTS, SOURCES  # noqa: E402

OUT = ROOT / "islandmorning" / "almanac_data" / "calendar.csv"
days = [dt.date(2028, 1, 1) + dt.timedelta(d) for d in range(366)]      # 2028 is a leap year

dated = {}
for m, d, y, text, town, art, src in DATED:
    dated.setdefault((m, d), []).append((y, text, town, art, src))

gaps = [day for day in days if (day.month, day.day) not in dated]
rng = random.Random(1602)                      # fixed seed: same calendar every build
pool = list(FACTS)
rng.shuffle(pool)

rows, last_art, last_town = {}, None, None
n_gap, n_fact = len(gaps), len(pool)
for i, day in enumerate(gaps):
    if (i + 1) * n_fact // n_gap > i * n_fact // n_gap and pool:
        pick = next((f for f in pool if f[2] != last_art and f[1] != last_town), pool[0])
        pool.remove(pick)
        text, town, art, src = pick
        rows[day] = ("fact", "", text, town, art, src)
        last_art, last_town = art, town
    else:
        rows[day] = ("weather", "", "", "Edgartown", "thermometer", "noaa")

for (m, d), items in dated.items():
    y, text, town, art, src = items[0]
    rows[dt.date(2028, m, d)] = ("dated", y, text, town, art, src)

with OUT.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "kind", "year", "text", "town", "art", "source", "url"])
    for day in days:
        kind, y, text, town, art, src = rows[day]
        name, url = SOURCES.get(src, ("NOAA / Northeast Regional Climate Center", "https://www.rcc-acis.org/"))
        w.writerow([day.strftime("%m-%d"), kind, y, text, town, art, name, url])

counts = {k: sum(1 for r in rows.values() if r[0] == k) for k in ("dated", "fact", "weather")}
print(f"wrote {OUT.relative_to(ROOT)}: {counts}")
