"""Sunrise, sunset and moon phase, computed locally (no API)."""
import datetime as dt
import math
from zoneinfo import ZoneInfo

from astral import Observer, moon
from astral.sun import sun

from . import config as C

TZ = ZoneInfo(C.TZ)
_OBS = Observer(latitude=C.LAT, longitude=C.LON)

_PHASES = [  # (upper bound on astral's 0–28 scale, name)
    (1, "New moon"), (6, "Waxing crescent"), (8, "First quarter"), (13, "Waxing gibbous"),
    (15, "Full moon"), (20, "Waning gibbous"), (22, "Last quarter"), (27, "Waning crescent"), (28.1, "New moon"),
]


def sun_times(day: dt.date) -> dict:
    s = sun(_OBS, date=day, tzinfo=TZ)
    length = s["sunset"] - s["sunrise"]
    return {"sunrise": s["sunrise"], "sunset": s["sunset"], "dawn": s["dawn"],
            "dusk": s["dusk"], "day_length": length}


def moon_phase(day: dt.date) -> dict:
    p = moon.phase(day)
    name = next(n for bound, n in _PHASES if p < bound)
    illum = (1 - math.cos(2 * math.pi * p / 28)) / 2
    return {"name": name, "age": p, "illumination": illum}
