"""Build site/data.json for islandalmanac.com: every day of the year, plus the drawings.

Run daily by the posting workflow (so weather days carry Edgartown's real NOAA
records), or by hand:  python tools/build_site.py
"""
import datetime as dt
import random
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from islandmorning import almanac, art, astro, fetch  # noqa: E402
from islandmorning.almanac_data.events import DATED, FACTS, SOURCES, is_somber  # noqa: E402
import re  # noqa: E402

logging.basicConfig(level=logging.WARNING)
OUT = ROOT / "site" / "data.json"


def big_line(e: dict) -> str:
    if e["kind"] == "dated":
        return str(e["year"])
    if e["kind"] == "weather":
        return e["day"].strftime("%B %-d")
    return e["town"].replace("Island-wide", "The Vineyard")


# NOAA tide-prediction stations around the island, and which one each town's facts use
TIDE_STATIONS = {"Edgartown": "8448558", "Oak Bluffs": "8448208", "Vineyard Haven": "8448157", "Menemsha": "8448725"}
TOWN_STATION = {"Edgartown": "Edgartown", "Oak Bluffs": "Oak Bluffs", "Tisbury": "Vineyard Haven",
                "West Tisbury": "Vineyard Haven", "Chilmark": "Menemsha", "Aquinnah": "Menemsha"}


def tides_and_sun(today: dt.date, days: int = 4) -> dict:
    """High/low tides (from the day before, so the curve can start at midnight) and sun times."""
    out = {"stations": {}, "sun": {}, "town_station": TOWN_STATION, "default_station": "Edgartown"}
    for name, sid in TIDE_STATIONS.items():
        try:
            rows = fetch.tides(sid, today - dt.timedelta(days=1), days + 1)
            out["stations"][name] = {"id": sid, "tides": [
                {"t": r["time"].strftime("%Y-%m-%dT%H:%M"), "ft": round(r["ft"], 1), "type": r["type"]} for r in rows]}
        except Exception as e:  # one harbor failing shouldn't sink the site
            logging.warning("tides %s: %s", name, e)
    for i in range(days):
        d = today + dt.timedelta(days=i)
        st = astro.sun_times(d)
        out["sun"][d.isoformat()] = {"rise": st["sunrise"].strftime("%H:%M"), "set": st["sunset"].strftime("%H:%M")}
    return out


YEAR_SKIP = re.compile(r"Nantucket|\bEvery\b|\bsince\b|\bnovel\b", re.I)


def year_events() -> list:
    """Island events tied to one year, for the keepsake prints: [year, text, month, day, town, art].
    Dated entries carry their month and day; facts that name exactly one year get 0, 0."""
    out = [[y, t, m, d, town, art_name] for m, d, y, t, town, art_name, *_ in DATED if not is_somber(m, d, y, t)]
    for t, town, art_name, *_ in FACTS:
        ys = set(re.findall(r"\b(1[6-9]\d\d|20[0-2]\d)\b", t))
        if len(ys) == 1 and not YEAR_SKIP.search(t):
            out.append([int(ys.pop()), t, 0, 0, town, art_name])
    return sorted(out)


def write_history() -> None:
    """Edgartown's daily weather for every year, one small file per calendar date (for the keepsake prints)."""
    try:
        rows = almanac._station_data()
    except Exception as e:  # noqa: BLE001
        print(f"weather history unavailable: {e}")
        return
    by_md: dict = {}
    for r in rows:
        vals = [almanac._num(v) for v in r[1:5]]
        if vals[0] is None and vals[1] is None:
            continue
        vals = [None if v is None else ("T" if v == 0.001 else (int(v) if i < 2 else round(v, 2)))
                for i, v in enumerate(vals)]
        by_md.setdefault(r[0][5:], {})[r[0][:4]] = vals
    hist = OUT.parent / "history"
    hist.mkdir(exist_ok=True)
    for md, years in by_md.items():
        (hist / f"{md}.json").write_text(json.dumps({"station": "Edgartown, MA (NOAA cooperative station)",
                                                     "y": years}, separators=(",", ":")))
    print(f"wrote {len(by_md)} weather history files")


# Days where the website leads with a different story than the Instagram post (year of the story).
SITE_LEAD = {"09-02": 2002}
# Somber stories post on Instagram only. On those days the website (home card, birthday lookup,
# share pictures) leads with the best gentle story of the same date: (year, opening words).
SITE_GENTLE = {
    "01-14": (2015, "The Appeals Court ruled in Kitras"), "01-17": (1889, "Explorer C. Suydam Cutting"),
    "01-18": (1859, "Nancy Luce's hen"), "01-19": (1865, "On his father's whaleship"), "01-26": (1789, "Massachusetts passed a law fixing"),
    "02-10": (1934, "Gazette editor Henry Beetle Hough"),
    "02-24": (1921, "The Gazette told readers"),
    "03-09": (1855, "A state resolve named commissioners"), "04-07": (1961, "Fire destroyed the Edgartown Playhouse on Main"),
    "05-08": (1822, "Congress made the road"), "06-14": (2012, "Island Grown Initiative"),
    "10-21": (2013, "Researcher William Waterway"), "11-19": (1669, "Tisbury's oldest town record"),
    "11-24": (2015, "The new Lagoon Pond drawbridge"), "11-27": (1991, "The state let Edgartown"),
    "11-06": (1863, "Edgartown soldier"), "11-14": (1820, "Nantucket sailors"),
    "12-03": (1964, "Oak Bluffs accepted"), "12-30": (1895, "The new U.S. Marine Hospital"),
}


def main() -> None:
    days = {}
    for i in range(366):
        day = dt.date(2028, 1, 1) + dt.timedelta(i)          # leap year: includes Feb 29
        e = almanac.build(day)
        days[day.strftime("%m-%d")] = {
            "kind": e["kind"], "kicker": e["kicker"], "big": big_line(e), "text": e["text"],
            "town": e["town"], "art": e["art"], "source": e["source"], "url": e.get("url", ""),
        }
        if e["kind"] == "weather":                              # prints use an island fact on weather days
            f = almanac.fallback_fact(day)
            days[day.strftime("%m-%d")]["alt"] = {"text": f["text"], "town": f["town"], "art": f["art"],
                                                  "source": f["source"], "url": f.get("url", "")}
    for md, year in SITE_LEAD.items():
        m, d = map(int, md.split("-"))
        hit = next(((t, town, a, k) for mm, dd, y, t, town, a, k, *_ in DATED if (mm, dd, y) == (m, d, year)), None)
        if hit:
            t, town, a, k = hit
            name, url = SOURCES.get(k, ("", ""))
            days[md] = {"kind": "dated", "kicker": f"On this day in {year}", "big": str(year), "text": t,
                        "town": town, "art": a, "source": name, "url": url}
    # Gentle lead for the website on Instagram's somber days; an island fact where the date has no other story.
    spare = [f for f in FACTS]
    used = {v["text"] for v in days.values()}
    spare = [f for f in spare if f[0] not in used]
    for md, v in list(days.items()):
        if v["kind"] != "dated" or md in SITE_LEAD:
            continue
        m, d = map(int, md.split("-"))
        if not is_somber(m, d, int(v["big"]), v["text"]):
            continue
        want = SITE_GENTLE.get(md)
        hit = next(((y, t, town, a, k) for mm, dd, y, t, town, a, k, *_ in DATED
                    if (mm, dd) == (m, d) and want and y == want[0] and t.startswith(want[1])), None)
        if hit:
            y, t, town, a, k = hit
            name, url = SOURCES.get(k, ("", ""))
            days[md] = {"kind": "dated", "kicker": f"On this day in {y}", "big": str(y), "text": t,
                        "town": town, "art": a, "source": name, "url": url}
        else:
            t, town, a, k = spare.pop(random.Random(m * 100 + d).randrange(len(spare)))
            name, url = SOURCES.get(k, ("", ""))
            days[md] = {"kind": "fact", "kicker": "Island fact", "big": town.replace("Island-wide", "The Vineyard"),
                        "text": t, "town": town, "art": a, "source": name, "url": url}
    drawings = {}
    for name in art.DRAWINGS:
        body = art.DRAWINGS[name]
        if "{island}" in body:
            body = body.replace("{island}", art._island_path())
        drawings[name] = " ".join(body.split())
    by_name = {}
    for n, u in SOURCES.values():
        by_name.setdefault(n, u)                                # one link per source name
    sources = sorted(set(by_name.items()) |
                     {("NOAA Applied Climate Information System (Edgartown station)", "https://www.rcc-acis.org/")})
    seal = art.seal_svg(ring=False)
    (OUT.parent / "favicon.svg").parent.mkdir(exist_ok=True)
    (OUT.parent / "favicon.svg").write_text(seal)
    data_today = tides_and_sun(dt.datetime.now(astro.TZ).date())
    dated = sorted([m, d, y, t] for m, d, y, t, *_ in DATED if not is_somber(m, d, y, t))   # prints and lookup stay gentle
    years = year_events()
    write_history()
    data = {"today": data_today, "dated": dated, "years": years, "seal": " ".join(seal.split()), "built": dt.date.today().isoformat(), "days": days, "drawings": drawings,
            "art_names": almanac.ART_NAMES, "sources": [{"name": n, "url": u} for n, u in sources]}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB, {len(days)} days, {len(drawings)} drawings)")


if __name__ == "__main__":
    main()
