"""Assemble fetched data into render-ready dicts and captions.

Only the NWS land forecast is required. Any other source that fails is shown
as "—" so a single outage doesn't block the morning post.
"""
from __future__ import annotations

import datetime as dt
import logging

from . import astro, fetch, outlook, tagging
from . import config as C
from .render import deg, fmt_t

log = logging.getLogger(__name__)


def _try(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception as e:  # noqa: BLE001
        log.warning("%s failed: %s", getattr(fn, "__name__", fn), e)
        return None


def _wind_text(p: dict) -> str:
    w = (p.get("wind") or "").replace(" to ", "–").replace(" mph", "")
    return f"{p.get('wind_dir', '')} {w} mph".strip() if w else "—"


def _highs(tides: list | None, day: dt.date) -> list[dt.datetime]:
    return [t["time"] for t in (tides or []) if t["type"] == "H" and t["time"].date() == day]


def _join_times(ts: list[dt.datetime]) -> str:
    return "  ·  ".join(fmt_t(t) for t in ts) if ts else "—"


def _marine_events(alerts: list | None) -> list[str]:
    return [a["event"] for a in (alerts or []) if any(z in a.get("area", "") for z in ("Sound", "Bay", "Waters"))] \
        or [a["event"] for a in (alerts or [])]


def daily(now: dt.datetime) -> dict:
    today = now.date()
    fc = fetch.forecast()  # required
    day_p = next((p for p in fc if p["is_day"] and p["start"].date() == today), fc[0])
    night_p = next((p for p in fc if not p["is_day"] and p["start"] >= day_p["start"]), None)

    obs = _try(fetch.observation)
    fresh_obs = obs and obs["time"] and (now - obs["time"]) < dt.timedelta(hours=2) and obs["temp_f"] is not None
    buoy = _try(fetch.buoy)
    vh = _try(fetch.tides, C.TIDE_STATIONS[C.TIDE_PRIMARY], today)
    other_name = next(n for n in C.TIDE_STATIONS if n != C.TIDE_PRIMARY)
    ob = _try(fetch.tides, C.TIDE_STATIONS[other_name], today)
    marine = _try(fetch.marine_forecast) or []
    alerts = _try(fetch.alerts) or []
    sun = astro.sun_times(today)
    moon = astro.moon_phase(today)

    m_period = outlook.pick_period(marine, ("TODAY", "THIS", "REST")) or (marine[0] if marine else None)
    o = outlook.assess(m_period["text"] if m_period else "", _marine_events(alerts))

    now_wind = ""
    if fresh_obs and obs["wind_mph"] is not None:
        now_wind = "Calm" if obs["wind_mph"] < 2 else f"{obs['wind_dir']} {round(obs['wind_mph'])} mph"
        if obs["gust_mph"]:
            now_wind += f", gusts {round(obs['gust_mph'])}"

    water_sub = "Buoy data unavailable"
    if buoy and buoy["wave_ft"] is not None:
        water_sub = f"Waves {buoy['wave_ft']:.0f} ft" + (f" · {buoy['period_s']:.0f} s" if buoy["period_s"] else "") \
            + f"  ·  buoy {C.BUOY_ID}"
    elif buoy:
        water_sub = f"Buoy {C.BUOY_ID}"

    ob_highs = _highs(ob, today)
    return {
        "date": today, "updated": now,
        "temp_now": obs["temp_f"] if fresh_obs else day_p["temp"],
        "obs_time": obs["time"] if fresh_obs else None,
        "high": day_p["temp"], "low": night_p["temp"] if night_p else None,
        "conditions": day_p["short"], "detail": day_p["detail"],
        "wind": _wind_text(day_p),
        "wind_sub": f"Gusts to {day_p['gust_mph']} mph" if day_p["gust_mph"] else "No strong gusts forecast",
        "now_wind": now_wind,
        "water_f": buoy["water_f"] if buoy else None, "water_sub": water_sub,
        "tides_text": _join_times(_highs(vh, today)),
        "tides_sub": f"{other_name}: " + ", ".join(fmt_t(t) for t in ob_highs) if ob_highs else "",
        "sunrise": sun["sunrise"], "sunset": sun["sunset"], "moon": moon["name"],
        "outlook": o, "alerts": alerts,
    }


def weekend(now: dt.datetime) -> dict:
    today = now.date()
    sat = today + dt.timedelta(days=(5 - today.weekday()) % 7)
    sun_d = sat + dt.timedelta(days=1)
    fc = fetch.forecast()
    marine = _try(fetch.marine_forecast) or []
    alerts = _try(fetch.alerts) or []
    vh = _try(fetch.tides, C.TIDE_STATIONS[C.TIDE_PRIMARY], sat, 2)
    days = []
    for d, prefixes in ((sat, ("SAT",)), (sun_d, ("SUN",))):
        dp = next((p for p in fc if p["is_day"] and p["start"].date() == d), None)
        np_ = next((p for p in fc if not p["is_day"] and p["start"].date() == d), None)
        if not dp:
            continue
        mp = outlook.pick_period(marine, prefixes)
        # alerts only count if they're still in effect that day
        evs = [a["event"] for a in alerts if not a["ends"] or a["ends"].date() >= d]
        days.append({
            "name": d.strftime("%A"), "date": d, "high": dp["temp"], "low": np_["temp"] if np_ else None,
            "conditions": dp["short"], "wind": _wind_text(dp) + (f", gusts {dp['gust_mph']}" if dp["gust_mph"] else ""),
            "tides_text": ", ".join(fmt_t(t) for t in _highs(vh, d)) or "—",
            "sunset": astro.sun_times(d)["sunset"],
            "outlook": outlook.assess(mp["text"], evs) if mp else None,
        })
    rng = f"{sat.strftime('%b %-d')}–{sun_d.strftime('%-d')}" if sat.month == sun_d.month \
        else f"{sat.strftime('%b %-d')}–{sun_d.strftime('%b %-d')}"
    return {"days": days, "range_text": rng, "updated": now}


# ---------------------------------------------------------------- captions
FOOT = ("Boat outlook is unofficial, based on the NWS marine forecast. Always confirm sailings with the Steamship Authority.\n"
        f"Data: National Weather Service, NOAA Tides & Currents, NDBC buoy {C.BUOY_ID}.")


def daily_caption(d: dict) -> str:
    o = d["outlook"]
    lines = [
        f"Good morning from Martha's Vineyard. {d['date'].strftime('%A, %B %-d')}.",
        "",
        f"{d['conditions']}. High {deg(d['high'])}, low {deg(d['low'])}. Wind {d['wind']}"
        + (f", {d['wind_sub'].lower()}" if "Gusts to" in d["wind_sub"] else "") + ".",
        f"Water {deg(d['water_f'])}F. {d['water_sub'].split('  ·')[0]}." if d["water_f"] is not None else None,
        f"High tide, {C.TIDE_PRIMARY}: {d['tides_text'].replace('  ·  ', ' and ')}." if d["tides_text"] != "—" else None,
        f"Sunrise {fmt_t(d['sunrise'])}, sunset {fmt_t(d['sunset'])}. {d['moon']}.",
        f"Boat outlook (unofficial): {o['headline']}. {o['detail']}.",
        "",
        FOOT, "", tagging.SIGN_OFF, tagging.daily_hashtags(d),
    ]
    return "\n".join(l for l in lines if l is not None)


def weekend_caption(w: dict) -> str:
    parts = [f"The weekend on Martha's Vineyard, {w['range_text']}", ""]
    for d in w["days"]:
        o = d["outlook"]
        parts.append(f"{d['name']}: {d['conditions']}, {deg(d['high'])}/{deg(d['low'])}. Wind {d['wind']}. "
                     f"Sunset {fmt_t(d['sunset'])}." + (f" Boats (unofficial): {o['short'].lower()}." if o else ""))
    parts += ["", FOOT, "", tagging.SIGN_OFF, tagging.weekend_hashtags(w)]
    return "\n".join(parts)
