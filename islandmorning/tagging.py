"""Martha's Vineyard tagging: hashtags, location tags, alt text, caption sign-off.

Instagram allows at most 5 hashtags per post (enforced since Dec 2025), so every
post gets 2 fixed brand tags plus 3 chosen for the day.
"""
from __future__ import annotations

import datetime as dt
import os

from . import config as C

MAX_HASHTAGS = 5
CORE = ["#marthasvineyard", "#islandmorningmv"]           # every post
TOWNS = [  # (town, hashtag); one featured per day, rotating through all six
    ("Vineyard Haven", "#vineyardhaven"), ("Oak Bluffs", "#oakbluffs"), ("Edgartown", "#edgartown"),
    ("West Tisbury", "#westtisbury"), ("Chilmark", "#chilmark"), ("Aquinnah", "#aquinnah"),
]
SEASON = {12: "#mvwinter", 1: "#mvwinter", 2: "#mvwinter", 3: "#mvspring", 4: "#mvspring", 5: "#mvspring",
          6: "#mvsummer", 7: "#mvsummer", 8: "#mvsummer", 9: "#mvfall", 10: "#mvfall", 11: "#mvfall"}
SIGN_OFF = "Island Morning · Martha's Vineyard, Massachusetts"

# Instagram location tags are Facebook Page IDs for a place. Find each once (see README)
# and set them in .env. Unset ones are skipped; the island-wide ID is the fallback.
LOCATION_ENV = {"Martha's Vineyard": "IG_LOCATION_MV", "Vineyard Haven": "IG_LOCATION_VINEYARD_HAVEN",
                "Oak Bluffs": "IG_LOCATION_OAK_BLUFFS", "Edgartown": "IG_LOCATION_EDGARTOWN",
                "West Tisbury": "IG_LOCATION_WEST_TISBURY", "Chilmark": "IG_LOCATION_CHILMARK",
                "Aquinnah": "IG_LOCATION_AQUINNAH", "Tisbury": "IG_LOCATION_VINEYARD_HAVEN"}


def town_of_day(day: dt.date) -> tuple[str, str]:
    return TOWNS[day.toordinal() % len(TOWNS)]


def location_id(town: str | None = None) -> str | None:
    for name in (town, "Martha's Vineyard"):
        if name and os.environ.get(LOCATION_ENV.get(name, ""), "").strip():
            return os.environ[LOCATION_ENV[name]].strip()
    return None


def _finish(tags: list[str]) -> str:
    out = list(dict.fromkeys(t.lower() for t in tags))[:MAX_HASHTAGS]
    assert len(out) <= MAX_HASHTAGS
    return " ".join(out)


def daily_hashtags(d: dict) -> str:
    _, town_tag = town_of_day(d["date"])
    rough_day = d["outlook"]["level"] != "calm" or d.get("alerts")
    topic = "#mvweather" if rough_day else "#mvsunrise"
    return _finish(CORE + [town_tag, SEASON[d["date"].month], topic])


def weekend_hashtags(w: dict) -> str:
    first = w["days"][0]["date"] if w["days"] else dt.date.today()
    _, town_tag = town_of_day(first)
    return _finish(CORE + ["#mvweekend", SEASON[first.month], town_tag])


def daily_alt_text(d: dict) -> str:
    from .render import deg, fmt_t
    parts = [f"Island Morning conditions card for Martha's Vineyard, {d['date'].strftime('%A, %B %-d')}.",
             f"{deg(d['temp_now'])}F and {d['conditions'].lower()}, high {deg(d['high'])}, low {deg(d['low'])}.",
             f"Wind {d['wind']}."]
    if d["water_f"] is not None:
        parts.append(f"Water {deg(d['water_f'])}F.")
    if d["tides_text"] != "—":
        parts.append(f"High tide at {C.TIDE_PRIMARY} {d['tides_text'].replace('  ·  ', ' and ')}.")
    parts.append(f"Sunset {fmt_t(d['sunset'])}. Unofficial boat outlook: {d['outlook']['headline']}.")
    return " ".join(parts)


def weekend_alt_text(w: dict) -> str:
    from .render import deg
    days = "; ".join(f"{x['name']} {x['conditions'].lower()}, {deg(x['high'])} and {deg(x['low'])}" for x in w["days"])
    return f"Island Morning weekend outlook for Martha's Vineyard, {w['range_text']}: {days}."
