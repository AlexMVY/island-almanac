"""Island Almanac special days: an extra Reel (also shared as a Story) for meaningful dates.

The days live in almanac_data/specials.json. Each Reel opens with a special intro card
(big seal, an "Island Almanac · Special" colour band, the occasion), then 4 or 5 story cards
from events.py in the daily card's layout, with one colour for the whole set, a thin band
along the top, the special's name where the date usually sits, and each story's real date
("May 30,") in place of "On this day in"."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from . import config as C

SPECIALS = C.PKG / "almanac_data" / "specials.json"
DEFAULT_POST_AT = "12:00"          # Eastern; Sundays use 16:00, after the 10:30 recap
MAX_TEXT = 200


def load() -> dict:
    return json.loads(SPECIALS.read_text())


def for_day(day: dt.date) -> dict | None:
    for s in load()["specials"]:
        if s["date"] == day.isoformat():
            return s
    return None


def post_at(s: dict) -> str:
    return s.get("post_at") or ("16:00" if dt.date.fromisoformat(s["date"]).weekday() == 6 else DEFAULT_POST_AT)


def theme_of(s: dict, looks: dict) -> tuple[dict, dict]:
    """(card theme, band) for a special."""
    from .render import _BY_NAME
    look = looks[s["look"]]
    t = dict(_BY_NAME[s.get("theme") or look.get("theme") or "harbor"])
    t.pop("bg2", None)
    return t, {"bg": look["band"], "fg": look["band_fg"]}


def _events():
    from .almanac_data import events as ev
    return ev


def resolve(s: dict) -> list[dict]:
    """The special's stories as card entries, checked: found once, not somber, short enough."""
    ev = _events()
    somber = set(ev.SOMBER)
    out = []
    for ref in s["stories"]:
        if "fact" in ref:
            hits = [f for f in ev.FACTS if f[0].startswith(ref["fact"])]
            if len(hits) != 1:
                raise ValueError(f"{s['key']}: fact {ref['fact']!r} matched {len(hits)}")
            text, town, art, src = hits[0]
            e = {"kind": "fact", "kicker": "Island fact", "text": text, "town": town, "art": art, "src": src}
        else:
            y, m, d = (int(x) for x in ref["date"].split("-"))
            hits = [x for x in ev.DATED if (x[0], x[1], x[2]) == (m, d, y) and x[3].startswith(ref.get("start", ""))]
            if len(hits) != 1:
                raise ValueError(f"{s['key']}: {ref['date']} matched {len(hits)} stories; add 'start'")
            if (m, d, y) in somber:
                raise ValueError(f"{s['key']}: {ref['date']} is on the somber list")
            _, _, _, text, town, art, src = hits[0]
            when = dt.date(2000, m, d).strftime("%B %-d,")
            e = {"kind": "dated", "year": y, "when": when, "text": text, "town": town, "art": art, "src": src,
                 "date": f"{m:02d}-{d:02d}"}
        if len(e["text"]) > MAX_TEXT:
            raise ValueError(f"{s['key']}: story too long for a card: {e['text'][:60]}…")
        name = ev.SOURCES.get(e.pop("src"))
        e["source"] = name[0] if name else ""
        out.append(e)
    return out


def entries(s: dict, day: dt.date, brand: str, handle: str) -> list[dict]:
    from . import art
    looks = load()["looks"]
    theme, band = theme_of(s, looks)
    es = resolve(s)
    n = len(es)
    for i, e in enumerate(es, 1):
        e.update(day=day, theme=theme, band=band["bg"], corner=f"{s['tag']} · {i} of {n}",
                 brand=brand, handle=handle, sketch=None)
        e["art"] = art.place_for(e["text"], e["art"], e.get("town", ""))
    return es


def render_intro(s: dict, path: Path, handle: str) -> Path:
    from . import art
    from .render import Canvas, SS, fit_font, font, hexrgb, mix
    t, band = theme_of(s, load()["looks"])
    bg, fg, lab = hexrgb(t["bg"]), hexrgb(t["fg"]), hexrgb(t["label"])
    muted = mix(t["fg"], t["bg"], 0.30)
    bbg, bfg = hexrgb(band["bg"]), hexrgb(band["fg"])
    M = 84
    cv = Canvas(1080, 1350, bg)
    cv.d.rectangle((0, 0, cv.w * SS, 118 * SS), fill=bbg)
    cv.text((cv.w / 2, 72), "ISLAND ALMANAC  ·  SPECIAL", font("sans-sb", 22), bfg, anchor="ms", tracking=5)
    seal = art.seal(250 * SS, ring=True, navy=t["fg"], sand=t["bg"], accent=t["accent"])
    cv.img.paste(seal, (int((cv.w / 2 - 125) * SS), int(170 * SS)), seal)
    cv.text((cv.w / 2, 500), s["kicker"].upper(), fit_font(cv, s["kicker"].upper(), "sans-sb", 22, cv.w - 2 * M, 16),
            lab, anchor="ms", tracking=4)
    y = 610
    for ln in s["title"]:
        cv.text((cv.w / 2, y), ln, fit_font(cv, ln, "serif-md", 100, cv.w - 2 * M, 50), fg, anchor="ms")
        y += 108
    sub = s.get("sub", "")
    if sub:
        cv.text((cv.w / 2, y + 8), sub, fit_font(cv, sub, "serif-it", 34, cv.w - 2 * M, 22), muted, anchor="ms")
    cv.d.rectangle((0, 1180 * SS, cv.w * SS, 1350 * SS), fill=bbg)
    im = art.image(s["art"], 300 * SS, navy=t["fg"], accent=t["accent"], fill=t["bg"])
    cv.img.paste(im, (int((cv.w / 2 - 150) * SS), int(905 * SS)), im)
    cv.text((M, 1278), "Swipe for the stories  →", font("sans-sb", 22), bfg, anchor="ls")
    cv.text((cv.w - M, 1278), handle, font("sans-md", 20), bfg, anchor="rs")
    return cv.save(path)


def _short(text: str) -> str:
    """The first sentence of a story, for the caption's list."""
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text).strip()


def caption(s: dict, es: list[dict]) -> str:
    lines = [s["lead"], ""]
    for e in es:
        head = str(e["year"]) if e["kind"] == "dated" else "•"
        lines.append(f"{head} {_short(e['text'])}")
    srcs = list(dict.fromkeys(e["source"] for e in es if e.get("source")))
    if srcs:
        from .almanac import _source_name
        lines += ["", "Sources: " + "; ".join(dict.fromkeys(_source_name(x) for x in srcs)) + "."]
    page = s.get("page", "/")
    lines += ["", "More island days at islandalmanac.com" + (page if page != "/" else "")]
    tags = ["#marthasvineyard"] + s.get("tags", []) + ["#mvhistory", "#islandalmanac"]
    lines.append(" ".join(list(dict.fromkeys(tags))[:5]))
    return "\n".join(lines)


def check_all() -> list[str]:
    """Problems with specials.json (an empty list when every special resolves)."""
    probs = []
    looks = load()["looks"]
    from . import art
    for s in load()["specials"]:
        try:
            resolve(s)
            theme_of(s, looks)
            if s["art"] not in art.DRAWINGS:
                probs.append(f"{s['key']}: no drawing named {s['art']}")
        except (ValueError, KeyError) as ex:
            probs.append(str(ex))
    return probs


def due(now: dt.datetime, state_posted: str | None = None, slack_hours: float = 3.0) -> dict | None:
    """Today's special, if its posting time has come (and not long gone) and it's confirmed."""
    s = for_day(now.date())
    if not s or s.get("confirmed") is False or state_posted == now.date().isoformat():
        return None
    hh, mm = (int(x) for x in post_at(s).split(":"))
    start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return s if start - dt.timedelta(minutes=10) <= now <= start + dt.timedelta(hours=slack_hours) else None
