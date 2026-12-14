"""Tide pages: /tides/ (all four harbors) and one page per harbor, rebuilt every morning.

This morning's highs and lows are written straight into the HTML so search engines and slow
phones see real times; /brand/tides.js then draws the live chart from /data.json.
Called from tools/build_pages.py after tools/build_site.py has written data.json.
"""
from __future__ import annotations

import datetime as dt
import json
from zoneinfo import ZoneInfo

HARBORS = {   # name: (slug, NOAA station, history topic, where the station is)
    "Edgartown": ("edgartown", "8448558", "edgartown", "Edgartown Harbor, between the town wharves and Chappaquiddick"),
    "Oak Bluffs": ("oak-bluffs", "8448208", "oak-bluffs", "Oak Bluffs Harbor, on Nantucket Sound"),
    "Vineyard Haven": ("vineyard-haven", "8448157", "tisbury", "Vineyard Haven Harbor, where the year-round ferries land"),
    "Menemsha": ("menemsha", "8448725", "chilmark", "Menemsha Harbor, the fishing village in Chilmark"),
}
TZ = ZoneInfo("America/New_York")

CSS = """
.tidebar{--fg:#042C53;--bg:#FAEEDA;--muted:#4F6077;--label:#2563A6;--rule:#E3D2B6;--disc:#F3E1C4;--accent:#EF9F27;
 margin:8px 0 28px;padding-top:16px;border-top:2px solid var(--rule);display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:14px 30px;align-items:center}
.tb-top{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
.tb-now{font:500 15px Inter,sans-serif}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-left:auto}
.chip{font:600 13px Inter,sans-serif;min-height:36px;padding:0 12px;border-radius:999px;border:1.5px solid var(--rule);background:none;color:var(--muted);cursor:pointer;display:inline-flex;align-items:center;text-decoration:none}
.chip[aria-pressed=true],.chip[aria-current=page]{background:var(--fg);color:var(--bg);border-color:var(--fg)}
.tcurve{width:100%;height:96px;display:block;overflow:visible}
.tcurve .area{fill:var(--disc)}.tcurve .line{fill:none;stroke:var(--fg);stroke-width:2.5}.tcurve .grid{stroke:var(--rule);stroke-width:1}
.tcwrap{position:relative}.tdot{position:absolute;width:12px;height:12px;margin:-6px 0 0 -6px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 2px var(--bg)}
.thours{display:flex;justify-content:space-between;font:500 12px Inter,sans-serif;color:var(--muted);margin-top:4px}
.tlist{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 18px}
.tlist li{font:500 15px Inter,sans-serif;white-space:nowrap}
.tlist b,.tsun b,.days b{display:block;font:600 12px Inter,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--label)}
.tlist small,.days small{color:var(--muted);font-size:13px}
.tsun{grid-column:2;display:flex;gap:18px;font:500 15px Inter,sans-serif;padding-top:10px;border-top:1px solid var(--rule)}
.tsun b{display:inline;margin-right:6px}
.tnote{grid-column:1/-1;font-size:13px;color:var(--muted)}
.days{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:0 0 28px}
.dcard{background:#FFF8EC;border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.dcard h3{font:500 17px Lora,Georgia,serif;margin:0 0 6px}
.dcard ul{list-style:none;margin:0;padding:0;display:grid;gap:3px;font:500 15px Inter,sans-serif}
.days b{display:inline-block;width:44px}
.dcard .sun{margin-top:6px;padding-top:6px;border-top:1px solid var(--line);font-size:13px;color:var(--soft)}
table.all{width:100%;border-collapse:collapse;margin:0 0 28px;font-size:15px}
table.all th,table.all td{text-align:left;padding:10px 8px;border-top:1px solid var(--line);vertical-align:top}
table.all th{font:600 12px Inter,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--soft)}
@media(max-width:700px){.tidebar{grid-template-columns:1fr}.tsun{grid-column:1}.chips{margin-left:0}.days{grid-template-columns:1fr}}
"""


def _fmt(hm: str) -> str:
    h, m = map(int, hm.split(":"))
    return f"{h % 12 or 12}:{m:02d} {'am' if h < 12 else 'pm'}"


def _long(d: dt.date) -> str:
    return f"{d:%A}, {d:%B} {d.day}"


def _rows(tides, d: dt.date):
    iso = d.isoformat()
    return [t for t in tides if t["t"].startswith(iso)]


def _li(t) -> str:
    return f'<li><b>{"High" if t["type"] == "H" else "Low"}</b>{_fmt(t["t"][11:])} <small>{t["ft"]:.1f} ft</small></li>'


def _brief(rows) -> str:
    return ", ".join(f'{"high" if t["type"] == "H" else "low"} {_fmt(t["t"][11:])}' for t in rows)


# How island tides run, for every tide page: plain facts that hold at all four harbors.
READING = ('<h2 style="font-size:24px">Reading the tides</h2><p>Martha\'s Vineyard gets two high tides and two low tides '
           'on most days, a little over six hours apart, so each day\'s tides come about 50 minutes later than the day '
           'before. The highest highs and lowest lows come around the new and full moon. Wind and storms can '
           'push the water well above or below the predicted heights, so check conditions before heading out on a falling tide.</p>')


def build_tides(site, page, esc, urls, base):
    import shutil
    shutil.rmtree(site / "tides", ignore_errors=True)
    today = dt.datetime.now(TZ).date()
    try:
        T = json.loads((site / "data.json").read_text()).get("today") or {}
    except Exception:
        T = {}
    stations, sun = T.get("stations", {}), T.get("sun", {})
    s_today = sun.get(today.isoformat())
    sun_html = (f'<div class="tsun" id="tSun"><span><b>Sunrise</b>{_fmt(s_today["rise"])}</span>'
                f'<span><b>Sunset</b>{_fmt(s_today["set"])}</span></div>') if s_today else '<div class="tsun" id="tSun"></div>'
    script = '<script type="module" src="/brand/tides.js"></script>'

    def tidebar(name, chips_html, live):
        rows = _rows(stations.get(name, {}).get("tides", []), today)
        listing = "".join(_li(t) for t in rows) if rows else "<li>Times unavailable right now</li>"
        return (f'<div class="tidebar" id="tideapp" data-station="{esc(name)}"><div class="tb-top"><span class="kick" style="margin:0">Today at {esc(name)}</span>'
                f'<span class="tb-now" id="tNow"></span><div class="chips" id="tChips"{" data-live=1" if live else ""}>{chips_html}</div></div>'
                '<div><div class="tcwrap"><svg class="tcurve" id="tCurve" viewBox="0 0 600 96" preserveAspectRatio="none" role="img" '
                'aria-label="Tide height through the day"></svg><span class="tdot" id="tDot" hidden></span></div>'
                '<div class="thours"><span>12 am</span><span>6 am</span><span>Noon</span><span>6 pm</span><span>12 am</span></div></div>'
                f'<ul class="tlist" id="tList">{listing}</ul>{sun_html}'
                f'<div class="tnote" id="tNote">NOAA tide predictions for {esc(name)}. Times are Eastern.</div></div>')

    def days(name):
        out = []
        for i in range(1, 4):
            d = today + dt.timedelta(days=i)
            rows = _rows(stations.get(name, {}).get("tides", []), d)
            if not rows:
                continue
            s = sun.get(d.isoformat())
            out.append(f'<div class="dcard"><h3>{_long(d)}</h3><ul>{"".join(_li(t) for t in rows)}</ul>'
                       + (f'<div class="sun">Sunrise {_fmt(s["rise"])} · Sunset {_fmt(s["set"])}</div>' if s else "") + "</div>")
        return f'<h2 style="font-size:24px">The next three days</h2><div class="days">{"".join(out)}</div>' if out else ""

    def tide_range(name):
        ts = stations.get(name, {}).get("tides", [])
        hi = [t["ft"] for t in ts if t["type"] == "H"]
        lo = [t["ft"] for t in ts if t["type"] == "L"]
        return round(sum(hi) / len(hi) - sum(lo) / len(lo), 1) if hi and lo else None

    # one page per harbor
    for name, (slug_, sid, topic, where) in HARBORS.items():
        others = "".join(f'<a class="chip" href="/tides/{s2}/"{" aria-current=page" if n2 == name else ""}>{esc(n2)}</a>'
                         for n2, (s2, *_r) in HARBORS.items())
        rows = _rows(stations.get(name, {}).get("tides", []), today)
        rng = tide_range(name)
        about = (f'<h2 style="font-size:24px">About these tides</h2><p>The times come from NOAA\'s tide predictions for station {sid}, '
                 f'at {esc(where)}.' + (f' Over these few days the water rises and falls about {rng} feet between low and high tide.' if rng else "")
                 + f' Times are Eastern and already allow for daylight saving.</p>'
                 + READING +
                 f'<p>Island history from {esc(name)}: <a href="/topics/{topic}/">read the stories</a>. All four harbors: '
                 f'<a href="/tides/">Martha\'s Vineyard tides today</a>.</p>')
        lede = (f'{_long(today)}: {_brief(rows)}.' if rows else f'High and low tides for {name}, from NOAA\'s predictions.')
        body = (f'<p class="kick">Martha\'s Vineyard tides</p><h1>{esc(name)} tides today</h1><p class="lede">{esc(lede)}</p>'
                + tidebar(name, others, False) + days(name) + about + f"<style>{CSS}</style>" + script)
        desc = (f"{name} tide times for {_long(today)}: {_brief(rows)}. Tide chart, the next three days, and sunrise and sunset."
                if rows else f"High and low tide times for {name}, Martha's Vineyard, with a tide chart and sunrise and sunset.")
        (site / "tides" / slug_).mkdir(parents=True, exist_ok=True)
        (site / "tides" / slug_ / "index.html").write_text(page(
            f"/tides/{slug_}/", f"{name} Tides Today · Tide Chart & Times · Martha's Vineyard", desc, body,
            [("Island Almanac", "/"), ("Tides", "/tides/"), (name, f"/tides/{slug_}/")]))
        urls.append((f"{base}/tides/{slug_}/", "0.7"))

    # overview: every harbor's times today, then the live chart
    trs = []
    for name, (slug_, *_r) in HARBORS.items():
        rows = _rows(stations.get(name, {}).get("tides", []), today)
        hi = ", ".join(_fmt(t["t"][11:]) for t in rows if t["type"] == "H") or "–"
        lo = ", ".join(_fmt(t["t"][11:]) for t in rows if t["type"] == "L") or "–"
        trs.append(f'<tr><td><a href="/tides/{slug_}/">{esc(name)}</a></td><td>{hi}</td><td>{lo}</td></tr>')
    table = f'<table class="all"><tr><th>Harbor</th><th>High tide</th><th>Low tide</th></tr>{"".join(trs)}</table>'
    chips = "".join(f'<a class="chip" href="/tides/{s2}/" data-st="{esc(n2)}"{" aria-pressed=true" if n2 == "Edgartown" else ""}>{esc(n2)}</a>'
                    for n2, (s2, *_r) in HARBORS.items())
    lede = f"{_long(today)}: high and low tides for the island's four harbors, from NOAA's predictions, with sunrise and sunset."
    body = (f'<p class="kick">Island Almanac</p><h1>Martha\'s Vineyard tides today</h1><p class="lede">{esc(lede)}</p>'
            + table + tidebar("Edgartown", chips, True) + days("Edgartown")
            + '<p>Pick a harbor for its own page, with the next three days of tides. Edgartown and Oak Bluffs face Nantucket Sound, '
              'Vineyard Haven faces Vineyard Sound, and Menemsha sits on the island\'s western end, so their times differ.</p>'
            + READING
            + f"<style>{CSS}</style>" + script)
    (site / "tides").mkdir(parents=True, exist_ok=True)
    (site / "tides" / "index.html").write_text(page(
        "/tides/", "Martha's Vineyard Tides Today · Edgartown, Oak Bluffs, Vineyard Haven, Menemsha",
        "Today's high and low tides on Martha's Vineyard for Edgartown, Oak Bluffs, Vineyard Haven and Menemsha, "
        "with a tide chart, the next three days, and sunrise and sunset.", body,
        [("Island Almanac", "/"), ("Tides", "/tides/")]))
