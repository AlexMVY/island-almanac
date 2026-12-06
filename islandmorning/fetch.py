"""Data fetchers. Each returns normalized Python data; network errors raise FetchError.

Set SAMPLE = True (via --sample) to read bundled fixtures instead of the network.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import time
from zoneinfo import ZoneInfo

import requests

from . import config as C

log = logging.getLogger(__name__)
TZ = ZoneInfo(C.TZ)
UTC = dt.timezone.utc
SAMPLE = False
_session = requests.Session()


class FetchError(RuntimeError):
    pass


# ---------------------------------------------------------------- transport
def _fixture(url: str) -> str:
    """Map a URL to a bundled fixture file (offline test mode)."""
    table = [
        ("/points/", "points.json"), ("/gridpoints/", "forecast.json"),
        ("/observations/latest", "observation.json"), ("/alerts/active", "alerts.json"),
        ("/zones/coastal/", "marine_zone.json"), ("/products/types/CWF", "cwf_list.json"),
        ("/products/", "cwf_product.json"), ("8448157", "tides_vh.json"),
        ("8448208", "tides_ob.json"), ("realtime2", "buoy_44020.txt"), ("/zones/", "zone.json"),
    ]
    for key, name in table:
        if key in url:
            return (C.FIXTURES / name).read_text()
    raise FetchError(f"no fixture for {url}")


def _get(url: str, params: dict | None = None, accept: str = "application/geo+json") -> str:
    if SAMPLE:
        return _fixture(url + "?" + json.dumps(params or {}))
    headers = {"User-Agent": C.USER_AGENT, "Accept": accept}
    last = None
    for attempt in range(4):
        try:
            r = _session.get(url, params=params, headers=headers, timeout=25)
            if r.status_code in (429, 500, 502, 503, 504):
                raise FetchError(f"{r.status_code} from {url}")
            r.raise_for_status()
            return r.text
        except (requests.RequestException, FetchError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise FetchError(f"GET {url} failed: {last}")


def _json(url: str, params: dict | None = None) -> dict:
    return json.loads(_get(url, params))


# ---------------------------------------------------------------- helpers
def c_to_f(c):
    return None if c is None else c * 9 / 5 + 32


def kmh_to_mph(v):
    return None if v is None else v * 0.621371


def deg_to_compass(deg):
    if deg is None:
        return ""
    pts = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    return pts[int((deg % 360) / 22.5 + 0.5) % 16]


def _parse_iso(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


# ---------------------------------------------------------------- NWS land forecast
def forecast() -> list[dict]:
    pts = _json(f"{C.NWS_BASE}/points/{C.LAT:.4f},{C.LON:.4f}")
    url = pts["properties"]["forecast"]
    data = _json(url)
    periods = []
    for p in data["properties"]["periods"]:
        detail = p.get("detailedForecast", "")
        gust = re.search(r"gusts as high as (\d+) mph", detail)
        precip = (p.get("probabilityOfPrecipitation") or {}).get("value")
        periods.append({
            "name": p["name"], "start": _parse_iso(p["startTime"]).astimezone(TZ),
            "is_day": p["isDaytime"], "temp": p["temperature"],
            "wind": p.get("windSpeed", ""), "wind_dir": p.get("windDirection", ""),
            "gust_mph": int(gust.group(1)) if gust else None,
            "short": p.get("shortForecast", ""), "detail": detail, "precip": precip,
        })
    return periods


def observation() -> dict:
    d = _json(f"{C.NWS_BASE}/stations/{C.OBS_STATION}/observations/latest")["properties"]
    val = lambda k: (d.get(k) or {}).get("value")
    t = _parse_iso(d.get("timestamp"))
    return {
        "time": t.astimezone(TZ) if t else None,
        "temp_f": c_to_f(val("temperature")),
        "text": d.get("textDescription") or "",
        "wind_mph": kmh_to_mph(val("windSpeed")),
        "gust_mph": kmh_to_mph(val("windGust")),
        "wind_dir": deg_to_compass(val("windDirection")),
    }


# ---------------------------------------------------------------- NWS alerts
def alerts(zones=None) -> list[dict]:
    zones = zones or C.ALERT_ZONES
    data = _json(f"{C.NWS_BASE}/alerts/active", {"zone": ",".join(zones)})
    out = []
    for f in data.get("features", []):
        p = f["properties"]
        if p.get("messageType") == "Cancel" or p.get("status") != "Actual":
            continue
        event = p.get("event", "")
        if not any(e.lower() in event.lower() for e in C.ALERT_EVENTS):
            continue
        ends = _parse_iso(p.get("ends") or p.get("expires"))
        onset = _parse_iso(p.get("onset") or p.get("effective"))
        out.append({
            "id": p.get("id") or f.get("id"), "event": event, "headline": p.get("headline") or "",
            "severity": p.get("severity"), "area": p.get("areaDesc", ""),
            "onset": onset.astimezone(TZ) if onset else None,
            "ends": ends.astimezone(TZ) if ends else None,
            "what": _nws_bullet(p.get("description", ""), "WHAT") or p.get("headline", ""),
            "when": _nws_bullet(p.get("description", ""), "WHEN"),
            "sent": _parse_iso(p.get("sent")),
        })
    return out


def _nws_bullet(desc: str, key: str) -> str:
    m = re.search(rf"\*\s*{key}\.\.\.(.*?)(?=\n\s*\n|\n\*|\Z)", desc, re.S)
    return " ".join(m.group(1).split()) if m else ""


# ---------------------------------------------------------------- NWS marine forecast
def marine_forecast(zone: str = C.OUTLOOK_ZONE) -> list[dict]:
    """Periods of the coastal waters forecast: [{'name': 'TODAY', 'text': '...'}].

    Tries the zone forecast endpoint first, then falls back to parsing the
    office's latest Coastal Waters Forecast (CWF) text product.
    """
    try:
        d = _json(f"{C.NWS_BASE}/zones/coastal/{zone}/forecast")
        periods = [{"name": p["name"].upper(), "text": p["detailedForecast"]}
                   for p in d["properties"]["periods"]]
        if periods:
            return periods
    except Exception as e:  # noqa: BLE001
        log.info("zone forecast unavailable (%s); falling back to CWF", e)
    lst = _json(f"{C.NWS_BASE}/products/types/CWF/locations/{C.NWS_OFFICE}")
    first = lst["@graph"][0]["@id"]
    text = _json(first)["productText"]
    return parse_cwf(text, zone)


def parse_cwf(text: str, zone: str) -> list[dict]:
    m = re.search(rf"^{zone}-.*?(?=^\$\$)", text, re.S | re.M)
    if not m:
        raise FetchError(f"{zone} not in CWF")
    seg = m.group(0)
    periods = []
    for pm in re.finditer(r"^\.([A-Z][A-Z ]+?)\.\.\.(.*?)(?=^\.[A-Z]|\Z)", seg, re.S | re.M):
        periods.append({"name": pm.group(1).strip(), "text": " ".join(pm.group(2).split())})
    return periods


# ---------------------------------------------------------------- tides
def tides(station: str, start: dt.date, days: int = 1) -> list[dict]:
    end = start + dt.timedelta(days=days - 1)
    d = _json(C.TIDES_BASE, {
        "product": "predictions", "application": "IslandMorning", "station": station,
        "begin_date": start.strftime("%Y%m%d"), "end_date": end.strftime("%Y%m%d"),
        "datum": "MLLW", "time_zone": "lst_ldt", "interval": "hilo", "units": "english", "format": "json",
    })
    if "predictions" not in d:
        raise FetchError(f"tides {station}: {d.get('error')}")
    return [{"time": dt.datetime.strptime(p["t"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ),
             "ft": float(p["v"]), "type": p["type"]} for p in d["predictions"]]


# ---------------------------------------------------------------- buoy
def buoy() -> dict:
    """Latest valid readings from NDBC realtime2 (most-recent row first; 'MM' = missing)."""
    lines = _get(C.BUOY_URL, accept="text/plain").splitlines()
    header = lines[0].lstrip("#").split()
    now = dt.datetime.now(UTC) if not SAMPLE else None
    found: dict = {}
    first_time = None
    for line in lines[2:40]:
        cols = dict(zip(header, line.split()))
        t = dt.datetime(int(cols["YY"]), int(cols["MM"]), int(cols["DD"]), int(cols["hh"]), int(cols["mm"]), tzinfo=UTC)
        first_time = first_time or t
        if now and (now - t).total_seconds() > C.BUOY_MAX_AGE_HOURS * 3600:
            break
        for k in ("WTMP", "WVHT", "DPD", "WSPD", "GST", "WDIR"):
            if k not in found and cols.get(k, "MM") != "MM":
                found[k] = float(cols[k])
    return {
        "time": first_time.astimezone(TZ) if first_time else None,
        "water_f": c_to_f(found.get("WTMP")),
        "wave_ft": found["WVHT"] * 3.28084 if "WVHT" in found else None,
        "period_s": found.get("DPD"),
        "wind_kt": found["WSPD"] * 1.94384 if "WSPD" in found else None,
        "gust_kt": found["GST"] * 1.94384 if "GST" in found else None,
        "wind_dir": deg_to_compass(found.get("WDIR")),
    }


# ---------------------------------------------------------------- id check
def describe_zone(zone: str) -> str:
    for kind in ("coastal", "forecast", "offshore"):
        try:
            d = _json(f"{C.NWS_BASE}/zones/{kind}/{zone}")
            return f"{kind}: {d['properties']['name']}"
        except Exception:  # noqa: BLE001
            continue
    return "NOT FOUND"
