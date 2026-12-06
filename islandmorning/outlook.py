"""Unofficial "boat outlook" derived from the NWS marine forecast + active alerts.

This is a heuristic read of wind and sea conditions, NOT ferry status.
Every rendering of it must carry "Unofficial · confirm with SSA".
"""
from __future__ import annotations

import re

from . import config as C

LEVELS = {
    "calm": {"headline": "Looks routine", "short": "Routine", "color": C.BLUE},
    "choppy": {"headline": "Choppy — delays possible", "short": "Choppy", "color": C.ACCENT},
    "rough": {"headline": "Rough — disruptions likely", "short": "Rough", "color": C.ROUGH_RED},
}
DISCLAIMER = "Unofficial · confirm with SSA"


def parse_marine(text: str) -> dict:
    """Pull wind (kt), gusts (kt), seas/waves (ft), fog from a marine forecast period."""
    t = text.replace("–", "-")
    winds = [int(x) for pair in re.findall(r"(\d+)\s*(?:to\s*(\d+)\s*)?kt", t) for x in pair if x]
    gusts = [int(x) for x in re.findall(r"gusts? (?:up )?to (\d+) kt", t, re.I)]
    sustained = [w for w in winds if w not in gusts] or winds
    seas = []
    for a, b in re.findall(r"(?:seas|waves)\s+(?:around\s+)?(\d+)(?:\s*to\s*(\d+))?\s*ft", t, re.I):
        seas += [int(a)] + ([int(b)] if b else [])
    if re.search(r"(?:seas|waves)\s+(?:1 ft or less|less than 1 ft)", t, re.I):
        seas.append(1)
    dirs = list(dict.fromkeys(re.findall(r"\b([NSEW]{1,3})\s+(?:winds?\s+)?\d", t)))
    fog = bool(re.search(r"vsby (?:1 nm or less|1/2 nm|less than 1)", t, re.I)) or "dense fog" in t.lower()
    m_low = min(sustained) if sustained else None
    return {
        "wind_lo": m_low, "wind_hi": max(sustained) if sustained else None,
        "gust": max(gusts) if gusts else None, "seas_hi": max(seas) if seas else None,
        "seas_lo": min(seas) if seas else None, "dir": "→".join(dirs[:2]),
        "fog": fog, "gale_text": bool(re.search(r"gale|storm force|hurricane force", t, re.I)),
    }


def assess(period_text: str, active_events: list[str] | None = None, zone_name: str = C.OUTLOOK_ZONE_NAME) -> dict:
    m = parse_marine(period_text or "")
    events = " ".join(active_events or []).lower()
    hit = lambda names: any(n.lower() in events for n in names)
    ge = lambda v, lim: v is not None and v >= lim

    if hit(C.ROUGH_EVENTS) or m["gale_text"] or ge(m["wind_hi"], C.ROUGH["wind_kt"]) \
            or ge(m["gust"], C.ROUGH["gust_kt"]) or ge(m["seas_hi"], C.ROUGH["seas_ft"]):
        level = "rough"
    elif hit(C.CHOPPY_EVENTS) or m["fog"] or ge(m["wind_hi"], C.CHOPPY["wind_kt"]) \
            or ge(m["gust"], C.CHOPPY["gust_kt"]) or ge(m["seas_hi"], C.CHOPPY["seas_ft"]):
        level = "choppy"
    else:
        level = "calm"

    bits = []
    if m["wind_hi"] is not None:
        rng = f"{m['wind_lo']}–{m['wind_hi']}" if m["wind_lo"] != m["wind_hi"] else f"{m['wind_hi']}"
        bits.append(f"{m['dir']} {rng} kt".strip())
    if m["gust"]:
        bits.append(f"gusts {m['gust']}")
    if m["seas_hi"] is not None:
        rng = f"{m['seas_lo']}–{m['seas_hi']}" if m["seas_lo"] != m["seas_hi"] else f"{m['seas_hi']}"
        bits.append(f"waves {rng} ft")
    if m["fog"]:
        bits.append("fog")
    detail = f"{zone_name}: " + ", ".join(bits) if bits else f"{zone_name}: forecast unavailable"
    info = LEVELS[level]
    return {"level": level, "headline": info["headline"], "short": info["short"], "color": info["color"],
            "detail": detail, "disclaimer": DISCLAIMER, "parsed": m}


def pick_period(periods: list[dict], prefixes: tuple[str, ...]) -> dict | None:
    """First marine period whose name starts with one of the prefixes (e.g. 'TODAY', 'SAT')."""
    for p in periods:
        if p["name"].upper().startswith(prefixes) and "NIGHT" not in p["name"].upper():
            return p
    return None
