"""Live vessel positions from AIS via AISStream.io (free WebSocket; needs AISSTREAM_API_KEY).

Privacy rule: only Class A position reports (commercial transponders) from
passenger or high-speed craft, or from names in KNOWN_FLEET. Recreational
Class B transponders are never subscribed to, so private boats never appear.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time

from . import config as C

log = logging.getLogger(__name__)
SAMPLE = False
URL = "wss://stream.aisstream.io/v0/stream"

# Collection area: Vineyard Sound + the approaches to Woods Hole, Falmouth, VH, OB.
BOX = (41.36, -70.78, 41.60, -70.44)          # south, west, north, east
LISTEN_SECONDS = int(os.environ.get("IM_AIS_LISTEN_SECONDS", "300"))   # docked ships report every ~3 min

PASSENGER_TYPES = set(range(60, 70)) | set(range(40, 50))   # passenger, high-speed craft
# Fallback for boats whose static data (ship type) hasn't arrived yet. Edit to match what you see.
KNOWN_FLEET = {"ISLAND HOME", "MARTHAS VINEYARD", "WOODS HOLE", "GOVERNOR", "KATAMA", "SANKATY",
               "EAGLE", "IYANOUGH", "ISLAND QUEEN"}

TERMINALS = {  # name: (lat, lon)
    "Woods Hole": (41.5222, -70.6694), "Vineyard Haven": (41.4558, -70.6000),
    "Oak Bluffs": (41.4577, -70.5562), "Falmouth": (41.5440, -70.6100), "Edgartown": (41.3895, -70.5110),
}


class AISError(RuntimeError):
    pass


def _nm(a, b) -> float:
    (la1, lo1), (la2, lo2) = a, b
    x = math.radians(lo2 - lo1) * math.cos(math.radians((la1 + la2) / 2))
    y = math.radians(la2 - la1)
    return math.hypot(x, y) * 3440.065


def _bearing(a, b) -> float:
    (la1, lo1), (la2, lo2) = a, b
    x = math.radians(lo2 - lo1) * math.cos(math.radians((la1 + la2) / 2))
    return math.degrees(math.atan2(x, math.radians(la2 - la1))) % 360


def _messages(seconds: int):
    if SAMPLE:
        for line in (C.FIXTURES / "ais_sample.jsonl").read_text().splitlines():
            yield json.loads(line)
        return
    key = os.environ.get("AISSTREAM_API_KEY", "").strip()
    if not key:
        raise AISError("AISSTREAM_API_KEY not set")
    from websockets.sync.client import connect
    s, w, n, e = BOX
    sub = {"APIKey": key, "BoundingBoxes": [[[s, w], [n, e]]],
           "FilterMessageTypes": ["PositionReport", "ShipStaticData"]}
    end = time.time() + seconds
    with connect(URL, open_timeout=30, close_timeout=5) as ws:
        ws.send(json.dumps(sub))
        while (left := end - time.time()) > 0:
            try:
                raw = ws.recv(timeout=left)
            except TimeoutError:
                break
            msg = json.loads(raw)
            if "error" in msg:
                raise AISError(msg["error"])
            yield msg


def collect(registry: dict | None = None, seconds: int = LISTEN_SECONDS) -> tuple[list[dict], dict]:
    """Listen, then return (vessels, updated registry). Registry remembers ship types across runs."""
    registry = dict(registry or {})
    latest: dict[str, dict] = {}
    for m in _messages(seconds):
        meta = m.get("MetaData", {})
        mmsi = str(meta.get("MMSI", ""))
        if not mmsi:
            continue
        body = m.get("Message", {})
        name = (meta.get("ShipName") or "").strip()
        if m.get("MessageType") == "ShipStaticData":
            sd = body.get("ShipStaticData", {})
            registry[mmsi] = {"name": (sd.get("Name") or name).strip(), "type": sd.get("Type"),
                              "dest": (sd.get("Destination") or "").strip()}
        elif m.get("MessageType") == "PositionReport":
            pr = body.get("PositionReport", {})
            if not pr.get("Valid", True):
                continue
            latest[mmsi] = {"mmsi": mmsi, "name": name, "lat": meta.get("latitude", pr.get("Latitude")),
                            "lon": meta.get("longitude", pr.get("Longitude")), "sog": pr.get("Sog"),
                            "cog": pr.get("Cog"), "heading": pr.get("TrueHeading"),
                            "nav": pr.get("NavigationalStatus"), "time": meta.get("time_utc")}
    vessels = []
    for mmsi, v in latest.items():
        reg = registry.get(mmsi, {})
        name = (v["name"] or reg.get("name") or "").upper()
        if not (reg.get("type") in PASSENGER_TYPES or name.replace("'", "") in KNOWN_FLEET):
            continue
        v["name"] = name.title().replace("Marthas", "Martha's") if name else f"MMSI {mmsi}"
        describe(v)
        vessels.append(v)
    vessels.sort(key=lambda v: (not v["underway"], v["name"]))
    log.info("AIS: %d position reports, %d passenger vessels kept", len(latest), len(vessels))
    return vessels, registry


def describe(v: dict) -> None:
    pos = (v["lat"], v["lon"])
    near = min(TERMINALS, key=lambda t: _nm(pos, TERMINALS[t]))
    sog = v.get("sog") or 0
    v["underway"] = sog >= 1.0 and v.get("nav") not in (1, 5)    # 1 anchored, 5 moored
    if not v["underway"]:
        v["status"] = f"At {near}" if _nm(pos, TERMINALS[near]) < 0.6 else "Stopped"
        return
    course = v["heading"] if v.get("heading") not in (None, 511) else v.get("cog")
    v["course"] = course
    toward = None
    if course is not None:
        best = None
        for t, tp in TERMINALS.items():
            d = _nm(pos, tp)
            off = abs((_bearing(pos, tp) - course + 180) % 360 - 180)
            if d > 0.4 and off < 30 and (best is None or d < best[1]):
                best = (t, d)
        toward = best[0] if best else None
    v["status"] = (f"Toward {toward}" if toward else "Underway") + f" · {sog:.0f} kn"
