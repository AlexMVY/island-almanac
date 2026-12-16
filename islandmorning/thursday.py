"""Island Almanac "Three for Thursday": a weekly Reel (also shared as a Story) of three undated facts,
each the story behind something still on the island today.

The sets live in almanac_data/thursday.json and post in order, one per Thursday from its start date,
skipping any Thursday that is a special day (specials.json). The look is its own: full 9:16 slides in
sea-glass colours, a big numeral, the drawing beside it and the fact on a cream note card."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

from . import config as C

DATA = C.PKG / "almanac_data" / "thursday.json"
MAX_TEXT = 200
W, H, M = 1080, 1920, 84
INTRO_S, FACT_S = 4.2, 5.6          # the facts get time to be read
COVER_MS = 3000                     # the finished intro

PAL = dict(bg="#A8D8CB", bg2="#5EAEA3", panel="#F8F4EA", fg="#0D3B40", lab="#1E6F68",
           accent="#E8715A", onbg="#0D3B40", pilltext="#F8F4EA")


def load() -> dict:
    return json.loads(DATA.read_text())


def _special_dates() -> set[str]:
    from . import special
    return {s["date"] for s in special.load()["specials"]}


def schedule(until: dt.date, data: dict | None = None) -> list[tuple[dt.date, dict]]:
    """(Thursday, set) pairs from the start date up to `until`, special days skipped."""
    data = data or load()
    d = dt.date.fromisoformat(data["start"])
    d += dt.timedelta(days=(3 - d.weekday()) % 7)
    skip, out, sets = _special_dates(), [], data["sets"]
    while d <= until and len(out) < len(sets):
        if d.isoformat() not in skip:
            out.append((d, sets[len(out)]))
        d += dt.timedelta(days=7)
    return out


def for_day(day: dt.date) -> dict | None:
    if day.weekday() != 3:
        return None
    return next((s for d, s in schedule(day) if d == day), None)


def due(now: dt.datetime, state_posted: str | None = None, slack_hours: float = 3.0) -> dict | None:
    s = for_day(now.date())
    if not s or state_posted == now.date().isoformat():
        return None
    hh, mm = (int(x) for x in load().get("post_at", "17:00").split(":"))
    start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return s if start - dt.timedelta(minutes=10) <= now <= start + dt.timedelta(hours=slack_hours) else None


def _curly(t: str) -> str:
    """Typewriter quotes to printed ones, for the card."""
    import re
    t = re.sub(r"(^|[\s(\u201c])'", "\\1\u2018", t)
    t = t.replace("'", "\u2019")
    t = re.sub(r'(^|[\s(])"', "\\1\u201c", t)
    return t.replace('"', "\u201d")


def source_line(e: dict) -> str:
    """The credit on the card: the outlet with its year ("MV Times, 2024"), or the article for Wikipedia."""
    import re
    from .almanac import _source_name
    src, url = e.get("source", ""), e.get("url", "")
    if e.get("credit"):
        return e["credit"]
    if not src:
        return ""
    if src.startswith(("Wikipedia", "Mass Audubon")) or re.search(r"\b1[6-9]\d\d\b|\b20\d\d\b", src):
        return src
    name = _source_name(src)
    m = re.search(r"/((?:19|20)\d\d)/\d\d/\d\d/", url)     # a dated news article's address
    return f"{name}, {m.group(1)}" if m else name


def resolve(s: dict) -> list[dict]:
    """The set's three facts as entries, checked: each found once in FACTS, short enough, drawable."""
    from . import art
    from .almanac_data import events as ev
    if len(s["facts"]) != 3:
        raise ValueError(f"{s['key']}: needs exactly 3 facts")
    out = []
    for ref in s["facts"]:
        hits = [f for f in ev.FACTS if f[0].startswith(ref["fact"])]
        if len(hits) != 1:
            raise ValueError(f"{s['key']}: fact {ref['fact']!r} matched {len(hits)}")
        text, town, drawing, key = hits[0][:4]
        text = _curly(ref.get("text", text))
        if len(text) > MAX_TEXT:
            raise ValueError(f"{s['key']}: {text[:40]!r} is over {MAX_TEXT} characters")
        drawing = ref.get("art", drawing)
        if drawing not in art.DRAWINGS:
            raise ValueError(f"{s['key']}: no drawing named {drawing}")
        src = ev.SOURCES.get(key, ("", ""))
        out.append(dict(text=text, town=ref.get("town", town), art=drawing, source=src[0], url=src[1],
                        credit=ref.get("credit")))
    return out


def check_all() -> list[str]:
    probs = []
    for s in load()["sets"]:
        try:
            resolve(s)
        except (ValueError, KeyError) as ex:
            probs.append(str(ex))
    return probs


# ---- drawing --------------------------------------------------------------------------------
def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def _back(x: float) -> float:
    x = min(1.0, max(0.0, x))
    c = 1.4
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def _layer():
    from PIL import Image
    from .render import Canvas, SS
    cv = Canvas(W, H, (0, 0, 0))
    cv.img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    from PIL import ImageDraw
    cv.d = ImageDraw.Draw(cv.img)
    return cv


def _down(cv):
    from PIL import Image
    return cv.img.resize((W, H), Image.LANCZOS)


def _background():
    from .render import gradient, SS
    from PIL import Image
    return gradient((W * SS, H * SS), PAL["bg"], PAL["bg2"], scale=SS).resize((W, H), Image.LANCZOS).convert("RGBA")


def _fade(im, a: float):
    if a >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(a, 0))))
    return im


class Fact:
    """One fact slide's layers, put together at any moment t."""

    def __init__(self, i: int, e: dict, handle: str):
        from . import art
        from .render import font, wrap, hexrgb, mix, SS
        self.e, self.bg = e, _background()
        c = hexrgb(PAL["onbg"])
        # header and handle: always there
        hd = _layer()
        y = 150
        seal = art.seal(70 * SS, ring=False, navy=PAL["onbg"], sand=PAL["bg"], accent=PAL["accent"])
        hd.img.paste(seal, (M * SS, (y - 10) * SS), seal)
        hd.text((M + 86, y + 26), "THREE FOR THURSDAY", font("sans-sb", 24), c, anchor="ls", tracking=4)
        hd.text((M + 86, y + 58), "Island Almanac", font("serif-it", 26), c, anchor="ls")
        pill = f"{i} OF 3"
        pf = font("sans-sb", 20)
        pw = hd.width(pill, pf, 2.5) + 44
        hd.rrect((W - M - pw, y + 2, W - M, y + 50), 24, fill=c)
        hd.text((W - M - 22, y + 34), pill, pf, hexrgb(PAL["pilltext"]), anchor="rs", tracking=2.5)
        hd.text((W / 2, 1790), handle, font("sans-md", 24), c, anchor="ms")
        self.head = _down(hd)
        # the numeral
        nm = _layer()
        nm.text((M - 14, 820), str(i), font("serif-md", 560), c, anchor="ls")
        self.num = _down(nm)
        # the note card
        pn = _layer()
        top, PM = 860, M + 36
        pn.rrect((M - 24, top, W - M + 24, 1700), 36, fill=hexrgb(PAL["panel"]))
        pn.circle((PM + 10, top + 74), 10, hexrgb(PAL["accent"]))
        pn.text((PM + 36, top + 84), e["town"].replace("Island-wide", "The Vineyard").upper(), font("sans-sb", 22),
                hexrgb(PAL["lab"]), anchor="ls", tracking=3)
        for ts in (78, 72, 66, 60, 54):
            tf = font("serif", ts)
            lines = wrap(pn, e["text"], tf, W - 2 * PM, 9)
            if top + 170 + ts * 1.3 * len(lines) < 1560:
                break
        yy = top + 205
        for ln in lines:
            pn.text((PM, yy), ln, tf, hexrgb(PAL["fg"]), anchor="ls")
            yy += ts * 1.3
        pn.line((PM, 1600), (PM + 80, 1600), hexrgb(PAL["accent"]), 4)
        src = source_line(e)
        if src:
            pn.text((PM, 1650), "\u2014 " + src, font("serif-it", 28), mix(PAL["fg"], PAL["panel"], 0.35), anchor="ls")
        self.panel = _down(pn)
        self.art_kw = dict(navy=PAL["onbg"], accent=PAL["accent"])
        self.art_size, self.art_xy = 400, (W - M - 400 + 10, 360)

    def frame(self, t: float, done: bool = False):
        from . import art
        f = self.bg.copy()
        f.alpha_composite(self.head)
        e = 1.0 if done else _ease(t / 0.55)
        f.alpha_composite(_fade(self.num, e), (0, int(60 * (1 - e))))
        e = 1.0 if done else _ease((t - 0.2) / 0.55)
        f.alpha_composite(_fade(self.panel, e), (0, int(90 * (1 - e))))
        p = 1.0 if done else (t - 0.35) / 1.6
        if p > 0:
            im = art.image_progress(self.e["art"], round(min(1.0, p), 3), self.art_size, **self.art_kw)
            f.alpha_composite(im, self.art_xy)
        return f.convert("RGB")


class Intro:
    def __init__(self, s: dict, handle: str, day: dt.date, tagline: list[str]):
        from . import art
        from .render import font, hexrgb, SS
        self.bg = _background()
        c, acc = hexrgb(PAL["onbg"]), hexrgb(PAL["accent"])
        self.seal = art.seal(300 * SS, ring=True, navy=PAL["onbg"], sand=PAL["bg"], accent=PAL["accent"]).resize((300, 300))
        L = _layer()
        L.text((W / 2, 760), "ISLAND ALMANAC", font("sans-sb", 26), c, anchor="ms", tracking=6)
        self.kick = _down(L)
        L = _layer()
        L.text((W / 2, 930), "Three", font("serif-md", 190), c, anchor="ms")
        self.t1 = _down(L)
        L = _layer()
        L.text((W / 2, 1100), "for Thursday", font("serif-it", 120), c, anchor="ms")
        L.line((W / 2 - 60, 1180), (W / 2 + 60, 1180), acc, 5)
        self.t2 = _down(L)
        L = _layer()
        L.rrect((M + 40, 1260, W - M - 40, 1520), 36, fill=hexrgb(PAL["panel"]))
        for k, ln in enumerate(tagline[:2]):
            L.text((W / 2, 1360 + 80 * k), ln, font("serif", 46), hexrgb(PAL["fg"]), anchor="ms")
        self.panel = _down(L)
        L = _layer()
        L.text((W / 2, 1625), s["title"].upper(), font("sans-sb", 24), c, anchor="ms", tracking=4)
        L.text((W / 2, 1790), f"{day:%B} {day.day}, {day.year}  \u00b7  {handle}", font("sans-md", 24), c, anchor="ms")
        self.foot = _down(L)

    def frame(self, t: float):
        f = self.bg.copy()
        k = max(_back(t / 0.7), 0.01)
        sz = max(1, int(300 * k))
        seal = _fade(self.seal.resize((sz, sz)), _ease(t / 0.3))
        f.alpha_composite(seal, (int(W / 2 - sz / 2), int(450 - sz / 2)))
        for im, t0, dy in ((self.kick, 0.45, 20), (self.t1, 0.6, 40), (self.t2, 0.8, 40), (self.panel, 1.1, 30),
                           (self.foot, 1.4, 16)):
            e = _ease((t - t0) / 0.45)
            if e > 0:
                f.alpha_composite(_fade(im, e), (0, int(dy * (1 - e))))
        return f.convert("RGB")


def _segment(maker, d: float, out: Path) -> Path:
    from . import weekly_reel as wr
    proc = wr._encode(["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(wr.FPS),
                       "-i", "-"], d, out, stdin=subprocess.PIPE)
    try:
        for i in range(int(d * wr.FPS) + 2):
            proc.stdin.write(maker(i / wr.FPS).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed on a Three for Thursday slide")
    return out


def render(s: dict, day: dt.date, out_dir: Path, handle: str) -> tuple[Path, list[dict]]:
    """Stills of every slide (for checking) and the Reel with its composed music."""
    from . import weekly_reel as wr
    out_dir.mkdir(parents=True, exist_ok=True)
    data = load()
    es = resolve(s)
    intro = Intro(s, handle, day, data.get("tagline", ["The story behind", "what\u2019s still here"]))
    facts = [Fact(i, e, handle) for i, e in enumerate(es, 1)]
    intro.frame(INTRO_S).save(out_dir / "00-intro.jpg", quality=92)
    for i, f in enumerate(facts, 1):
        f.frame(0, done=True).save(out_dir / f"{i:02d}-fact.jpg", quality=92)
    segs = [_segment(intro.frame, INTRO_S, out_dir / "seg-00.mp4")]
    for i, f in enumerate(facts, 1):
        segs.append(_segment(f.frame, FACT_S, out_dir / f"seg-{i:02d}.mp4"))
    mp4 = wr.join(segs, [INTRO_S] + [FACT_S] * len(facts), day, out_dir / "thursday.mp4")
    return mp4, es


def caption(s: dict, es: list[dict]) -> str:
    lines = [f"Three for Thursday: {s['title']}. The story behind what\u2019s still here.", ""]
    for i, e in enumerate(es, 1):
        lines.append(f"{i}. {e['text']}")
    srcs = list(dict.fromkeys(source_line(e) for e in es if e.get("source")))
    if srcs:
        lines += ["", "Sources: " + "; ".join(srcs) + "."]
    page = s.get("page", "/thursday/").rstrip("/")
    lines += ["", f"More island stories at islandalmanac.com{page} (link in bio)",
              "#marthasvineyard #threeforthursday #mvhistory #islandalmanac"]
    return "\n".join(lines)
