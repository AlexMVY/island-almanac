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


# Island accounts to tag when a fact comes from them (each handle checked on Instagram, Dec 2026).
SOURCE_HANDLES = [
    ("Vineyard Gazette", "@vineyardgazette"),
    ("MV Times", "@marthasvineyardtimes"),
    ("Martha's Vineyard Magazine", "@marthasvineyardmagazine"),
    ("Martha's Vineyard Museum", "@mvmuseum"),
    ("Martha's Vineyard Camp Meeting Association", "@mvcampmeeting"),
    ("The Trustees", "@thetrustees"),
    ("Mass Audubon", "@massaudubon"),
]
TOPIC_HANDLES = [
    (re.compile(r"Polly Hill", re.I), "@pollyhillarboretum"),
    (re.compile(r"Sheriff's Meadow", re.I), "@sheriffsmeadow"),
    (re.compile(r"\bDerby\b"), "@mvderby"),
    (re.compile(r"Campground|camp meeting|Tabernacle|Wesleyan Grove|Illumination", re.I), "@mvcampmeeting"),
    (re.compile(r"Mytoi|Cape Poge|Wasque|Long Point", re.I), "@thetrustees"),
]

QUESTIONS = {
    "lighthouse": "Which Vineyard lighthouse is your favorite?",
    "gayhead": "When did you last watch the sun go down at the Gay Head cliffs?",
    "cliffs": "When did you last watch the sun go down at the Gay Head cliffs?",
    "lens": "Have you seen the Gay Head lens at the Museum?",
    "fin": "Were you, or someone in your family, on the island for Jaws?",
    "ferry": "What's your best (or worst) ferry story?",
    "ship": "What's your best (or worst) ferry story?",
    "chappyferry": "How many times have you ridden the Chappy ferry?",
    "carousel": "Did you ever catch the brass ring?",
    "gingerbread": "Do you have a favorite cottage in the Campground?",
    "tabernacle": "Have you been to Illumination Night?",
    "lantern": "Have you been to Illumination Night?",
    "fish": "What's the best fish you've caught off the Vineyard?",
    "train": "Can you picture a train running along State Beach?",
    "fair": "What's your must-do at the Ag Fair?",
    "barn": "What's your favorite stop in West Tisbury?",
    "chicken": "Have you visited Nancy Luce's grave?",
    "flower": "What's your favorite garden on the island?",
    "tree": "Where's your favorite island walk?",
    "whale": "Have you ever seen a whale off the Vineyard?",
    "quahog": "Steamers, quahogs or oysters?",
    "plane": "Do you fly or take the boat to the island?",
    "umbrella": "What's your favorite Vineyard beach?",
    "bike": "What's your favorite bike ride on the island?",
    "sailboat": "What's your favorite harbor on the island?",
    "lobsterpot": "Have you watched the sunset from Menemsha?",
    "newspaper": "Gazette, Times, or both?",
    "snow": "What's the wildest weather you've seen on the island?",
    "thermometer": "What's the wildest weather you've seen on the island?",
    "rain": "What's the wildest weather you've seen on the island?",
    "storm": "Where were you for the last big storm on the island?",
    "sun": "Where do you go on the hottest island days?",
}


def handles(e: dict, limit: int = 2) -> list[str]:
    """Island accounts worth tagging: the fact's source first, then accounts tied to its subject."""
    found = [h for name, h in SOURCE_HANDLES if e.get("source", "").startswith(name)]
    found += [h for rx, h in TOPIC_HANDLES if rx.search(e.get("text", ""))]
    return list(dict.fromkeys(found))[:limit]


def question(e: dict) -> str:
    """A conversation starter on about half the days (alternating), matched to the drawing or town."""
    if e["day"].toordinal() % 2:
        return ""
    if e["art"] in QUESTIONS:
        return QUESTIONS[e["art"]]
    if e["town"] in TOWN_TAGS and e["town"] != "Island-wide":
        return f"What's your favorite spot in {e['town']}?"
    return "Did you know this one?"


def caption(e: dict) -> str:
    day = e["day"]
    date = day.strftime("%B %-d")
    place = "" if e["town"] in ("Island-wide", "") else f" · {e['town']}"
    first = {"dated": f"{date} in Martha's Vineyard history{place}",
             "fact": f"Martha's Vineyard island fact{place}",
             "weather": f"{date} in Martha's Vineyard weather history"}[e["kind"]]
    lead = {"dated": f"On this day in {e['year']}: ", "fact": "", "weather": ""}[e["kind"]]
    lines = [first, "", lead + e["text"]]
    if e.get("bonus"):
        lines += ["", "Weather almanac: " + e["bonus"]]
    q = question(e)
    if q:
        lines += ["", q]
    tagged = handles(e)
    lines += ["", f"Source: {e['source']}" + (f" {' '.join(tagged)}" if tagged else ""), "",
              f"{BRAND} · {HANDLE} · islandalmanac.com"]
    tags = ["#marthasvineyard", "#mvhistory", TOWN_TAGS.get(e["town"], "#vineyardlife"), "#onthisday", "#islandalmanac"]
    lines.append(" ".join(dict.fromkeys(tags)))      # Instagram counts at most 5
    return "\n".join(lines)


def alt_text(e: dict) -> str:
    return (f"{BRAND} card for {e['day'].strftime('%B %-d')}: line drawing ({ART_NAMES.get(e['art'], e['art'])}) and the text: "
            f"{e['kicker']}. {e['text']}")
