"""Island Almanac: a daily 'on this day' post for Martha's Vineyard.

Content comes from almanac_data/calendar.csv (built by tools/build_calendar.py).
Weather days, and a bonus line on every other day, use Edgartown's daily records
from NOAA's Applied Climate Information System (station 192501, 1946–present).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import logging
import random
import re

import requests

from . import config as C

log = logging.getLogger(__name__)
SAMPLE = False
CALENDAR = C.PKG / "almanac_data" / "calendar.csv"
ACIS_URL = "https://data.rcc-acis.org/StnData"
ACIS_STATION = "192501 2"           # EDGARTOWN, MA (NWS cooperative station)
CACHE = C.ROOT / "acis_edgartown.json"

BRAND = "Island Almanac"
# Not secret: which Instagram account and Meta business portfolio to post through.
# (Repository variables ALMANAC_IG_USER_ID / ALMANAC_BUSINESS_ID override these.)
IG_USER_ID = "17841466156944787"
BUSINESS_ID = "1025671863927282"
HANDLE = "@island_almanac"
HASHTAGS = ["#marthasvineyard", "#islandalmanac", "#mvhistory", "#onthisday"]
TOWN_TAGS = {"Edgartown": "#edgartown", "Oak Bluffs": "#oakbluffs", "Tisbury": "#vineyardhaven",
             "Aquinnah": "#aquinnah", "Chilmark": "#chilmark", "West Tisbury": "#westtisbury",
             "Island-wide": "#vineyardlife"}


def entry(day: dt.date) -> dict:
    key = day.strftime("%m-%d")
    with CALENDAR.open() as f:
        for row in csv.DictReader(f):
            if row["date"] == key:
                return row
    raise KeyError(key)


def fallback_fact(day: dt.date) -> dict:
    """A fact for a weather day when NOAA is unreachable (stable choice per date)."""
    with CALENDAR.open() as f:
        facts = [r for r in csv.DictReader(f) if r["kind"] == "fact"]
    r = dict(random.Random(day.toordinal()).choice(facts))
    r["date"] = day.strftime("%m-%d")
    return r


# ---------------------------------------------------------------- NOAA records
def _num(v: str):
    if v in ("M", "S", "", None):
        return None
    if v == "T":
        return 0.001
    v = re.sub(r"[A-Za-z]+$", "", v)
    try:
        return float(v)
    except ValueError:
        return None


def _station_data() -> list:
    """Full period of record. Cached for a day so re-runs don't hit the API again."""
    if SAMPLE:
        return json.loads((C.FIXTURES / "acis_sample.json").read_text())["data"]
    try:
        cached = json.loads(CACHE.read_text())
        if cached.get("fetched") == dt.date.today().isoformat():
            return cached["data"]
    except (FileNotFoundError, ValueError):
        pass
    body = {"sid": ACIS_STATION, "sdate": "por", "edate": "por", "elems": ["maxt", "mint", "pcpn", "snow"]}
    r = requests.post(ACIS_URL, json=body, timeout=60, headers={"User-Agent": C.USER_AGENT})
    r.raise_for_status()
    data = r.json()["data"]
    try:
        CACHE.write_text(json.dumps({"fetched": dt.date.today().isoformat(), "data": data}))
    except OSError:
        pass
    return data


def records(day: dt.date) -> dict | None:
    """Record high/low/rain/snow for this calendar date at Edgartown."""
    try:
        data = _station_data()
    except Exception as e:  # noqa: BLE001
        log.warning("NOAA records unavailable: %s", e)
        return None
    md = day.strftime("-%m-%d")
    rows = [r for r in data if r[0].endswith(md) and r[0][:4] != str(day.year)]
    if len(rows) < 30:
        return None

    def best(idx, pick):
        vals = [(v, int(r[0][:4])) for r in rows if (v := _num(r[idx])) is not None]
        if not vals:
            return None
        target = pick(v for v, _ in vals)
        return target, max(y for v, y in vals if v == target)      # most recent year if tied
    out = {"years": len(rows), "first_year": min(int(r[0][:4]) for r in rows),
           "high": best(1, max), "low": best(2, min), "rain": best(3, max), "snow": best(4, max)}
    return out


def records_text(day: dt.date, rec: dict, short: bool = False) -> str:
    md = day.strftime("%B %-d")
    parts = []
    if rec.get("high"):
        parts.append(f"warmest {md}: {rec['high'][0]:.0f}°F in {rec['high'][1]}")
    if rec.get("low"):
        parts.append(f"coldest: {rec['low'][0]:.0f}°F in {rec['low'][1]}")
    if short:
        return "Edgartown's " + ", ".join(parts) + "."
    s = rec.get("snow")
    w = rec.get("rain")
    if s and s[0] >= 1:
        parts.append(f"snowiest: {s[0]:g} inches in {s[1]}")
    elif w and w[0] >= 0.5:
        parts.append(f"wettest: {w[0]:.2f} inches of rain in {w[1]}")
    return ("On the books since " + str(rec["first_year"]) + ", Edgartown's " + "; ".join(parts) + ".")


ART_NAMES = {"gingerbread": "a gingerbread cottage", "tabernacle": "the Campground Tabernacle",
             "gayhead": "the Gay Head cliffs and lighthouse", "chappyferry": "the Chappy ferry",
             "whale": "a whale's tail", "quahog": "a quahog shell", "cranberry": "a cranberry sprig",
             "heathhen": "a heath hen", "lobsterpot": "a lobster pot and buoy",
             "captainhouse": "a captain's house with a widow's walk", "compass": "a compass rose",
             "stonewall": "a stone wall", "lens": "a Fresnel lens", "umbrella": "a beach umbrella",
             "flower": "a dogwood blossom", "scroll": "a charter scroll", "fin": "a shark fin"}


def weather_art(day: dt.date, rec: dict) -> str:
    """A drawing that fits the season and the day's records, rotated so weather days don't all look alike."""
    if rec.get("snow") and rec["snow"][0] >= 1:
        pool = ["snow", "thermometer", "snow", "stonewall"]
    elif 5 <= day.month <= 9:
        pool = ["sun", "umbrella", "rain", "sailboat", "thermometer", "bike", "quahog"]
    else:
        pool = ["rain", "thermometer", "lighthouse", "storm", "island", "stonewall", "sheep"]
    return pool[day.toordinal() % len(pool)]


# ---------------------------------------------------------------- build the post
def build(day: dt.date) -> dict:
    """Everything the card and caption need for one day."""
    e = dict(entry(day))
    rec = records(day)
    if e["kind"] == "weather":
        if rec:
            e.update(text=records_text(day, rec), art=weather_art(day, rec))
        else:
            e = fallback_fact(day)
    e["bonus"] = records_text(day, rec, short=True) if rec and e["kind"] != "weather" else ""
    e["day"] = day
    e["kicker"] = {"dated": f"On this day in {e.get('year')}", "fact": "Island fact",
                   "weather": "Weather almanac"}[e["kind"]]
    return e


def caption(e: dict) -> str:
    day = e["day"]
    lead = {"dated": f"On this day in {e['year']}: ", "fact": "Island fact: ", "weather": ""}[e["kind"]]
    lines = [f"{day.strftime('%B %-d')} on Martha's Vineyard", "", lead + e["text"]]
    if e.get("bonus"):
        lines += ["", "Weather almanac: " + e["bonus"]]
    lines += ["", f"Source: {e['source']}", "", f"{BRAND} · {HANDLE}"]
    tags = HASHTAGS + [TOWN_TAGS.get(e["town"], "#vineyardlife")]
    lines.append(" ".join(dict.fromkeys(tags))[:200])
    return "\n".join(lines)


def alt_text(e: dict) -> str:
    return (f"{BRAND} card for {e['day'].strftime('%B %-d')}: line drawing ({ART_NAMES.get(e['art'], e['art'])}) and the text: "
            f"{e['kicker']}. {e['text']}")
