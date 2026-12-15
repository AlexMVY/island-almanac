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


def theme_of(s: dict) -> dict:
    """The special's colours: a card theme plus its own fade (bg2), the same on every slide."""
    from .render import _BY_NAME
    t = dict(_BY_NAME[s["theme"]])
    t["bg2"] = s.get("fade") or t["bg"]
    return t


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
    theme = theme_of(s)
    es = resolve(s)
    n = len(es)
    for i, e in enumerate(es, 1):
        e.update(day=day, theme=theme, corner=f"{s['tag']} · {i} of {n}",
                 brand=brand, handle=handle, sketch=None)
        e["art"] = art.place_for(e["text"], e["art"], e.get("town", ""))
    return es


# ---- the intro: full-height 9:16, animated -------------------------------------------------
IW, IH = 1080, 1920
SEAL_C, SEAL_R = (540, 640), 170
ART_TOP, ART_SIZE = 1290, 320
INTRO_S = 4.6                      # seconds on screen; everything has landed by about 2.9 s
COVER_MS = 3200                    # the Reel's cover frame: the finished intro


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def _back(x: float) -> float:     # a small overshoot, like a stamp landing
    x = min(1.0, max(0.0, x))
    c = 1.4
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def _text_layer(text: str, kind: str, size: int, color, max_w: int, tracking: float = 0):
    """One line of text on its own transparent layer (drawn 2x, then halved for clean edges)."""
    from PIL import Image, ImageDraw
    from .render import font, SS
    f = font(kind, size)
    while f.getlength(text) / SS + tracking * len(text) > max_w and size > 14:
        size -= 2
        f = font(kind, size)
    w = int(f.getlength(text) + tracking * SS * len(text)) + 8 * SS
    h = int(size * SS * 1.5)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 4 * SS
    for ch in text if tracking else [text]:
        d.text((x, h * 0.75), ch, font=f, fill=tuple(color) + (255,), anchor="ls")
        x += f.getlength(ch) + tracking * SS
    return im.resize((w // SS, h // SS), Image.LANCZOS)


class Intro:
    """Every layer of a special's intro, ready to be put together at any moment t (seconds)."""

    def __init__(self, s: dict, handle: str):
        import math
        import random
        from PIL import Image, ImageDraw, ImageFilter
        from . import art
        from .render import gradient, hexrgb, mix, SS
        self.s, self.t = s, theme_of(s)
        t = self.t
        self.fg, self.lab, self.acc = hexrgb(t["fg"]), hexrgb(t["label"]), hexrgb(t["accent"])
        muted = mix(t["fg"], t["bg"], 0.30)
        bg = gradient((IW, IH), t["bg"], t["bg2"], scale=IH / 1350 * 0.9).convert("RGBA")
        glow = Image.new("L", (IW, IH), 0)                      # a soft light behind the seal
        ImageDraw.Draw(glow).ellipse((SEAL_C[0] - 330, SEAL_C[1] - 330, SEAL_C[0] + 330, SEAL_C[1] + 330), fill=90)
        glow = glow.filter(ImageFilter.GaussianBlur(90))
        light = (255, 255, 255) if sum(hexrgb(t["bg"])) < 380 else (255, 255, 250)
        bg.paste(Image.new("RGBA", (IW, IH), light + (255,)), (0, 0), glow)
        self.bg = bg
        self.seal = art.seal(SEAL_R * 2 * 2, ring=True, navy=t["fg"], sand=t["bg"], accent=t["accent"])
        self.badge = self._badge()
        self.kicker = _text_layer(s["kicker"].upper(), "sans-sb", 24, self.lab, 900, tracking=4)
        self.titles = [_text_layer(ln, "serif-md", 116, self.fg, 960) for ln in s["title"]]
        self.sub = _text_layer(s.get("sub", ""), "serif-it", 36, muted, 940) if s.get("sub") else None
        self.swipe = _text_layer("Swipe for the stories  \u2192", "sans-sb", 24, self.fg, 600)
        self.handle = _text_layer(handle, "sans-md", 22, self.lab, 400)
        self.art_kw = dict(navy=t["fg"], accent=t["accent"], fill="none")
        rng = random.Random(s["key"])
        motif = s.get("motif", "rays")
        self.motif = motif
        if motif == "rays":       # a slow-turning sunburst behind the seal
            R = 1500
            im = Image.new("RGBA", (R * 2, R * 2), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            col = self.lab + (40,)
            for k in range(28):
                a0 = 2 * math.pi * k / 28
                a1 = a0 + math.pi / 28 * 0.55
                d.polygon([(R, R), (R + R * math.cos(a0), R + R * math.sin(a0)),
                           (R + R * math.cos(a1), R + R * math.sin(a1))], fill=col)
            hole = Image.new("L", im.size, 255)
            ImageDraw.Draw(hole).ellipse((R - SEAL_R - 40, R - SEAL_R - 40, R + SEAL_R + 40, R + SEAL_R + 40), fill=0)
            im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", im.size, 0), hole))
            self.rays = im
        elif motif == "dots":     # confetti, snow or lantern light drifting down
            cols = [self.acc, self.lab, self.fg]
            self.dots = [(rng.uniform(0, IW), rng.uniform(0, IH), rng.uniform(3, 9), rng.uniform(25, 70),
                          rng.choice(cols), rng.uniform(0, 6.28)) for _ in range(90)]

    def _badge(self):
        from PIL import Image, ImageDraw
        from .render import font, SS
        txt = "ISLAND ALMANAC  \u00b7  SPECIAL"
        f = font("sans-sb", 22)
        tw = int(f.getlength(txt) / SS + 4.5 * len(txt))
        w, h = tw + 64, 58
        im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius=h * SS // 2, fill=self.fg + (255,))
        bgc = tuple(int(self.t["bg"][i:i + 2], 16) for i in (1, 3, 5))
        x = 32 * SS
        for ch in txt:
            d.text((x, h * SS * 0.68), ch, font=f, fill=bgc + (255,), anchor="ls")
            x += f.getlength(ch) + 4.5 * SS
        return im.resize((w, h), Image.LANCZOS)

    def _motif(self, frame, t: float):
        import math
        from PIL import Image, ImageDraw
        fade = _ease(t / 0.8)
        if self.motif == "rays":
            r = self.rays.rotate(-7 * t, resample=Image.BICUBIC)
            R = r.width // 2
            crop = r.crop((R - SEAL_C[0], R - SEAL_C[1], R - SEAL_C[0] + IW, R - SEAL_C[1] + IH))
            if fade < 1:
                crop.putalpha(crop.getchannel("A").point(lambda v: int(v * fade)))
            frame.alpha_composite(crop)
        elif self.motif == "rings":     # ripples spreading out from the seal, like a light's beam or a stone in a pond
            lay = Image.new("RGBA", (IW, IH), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            for k in range(5):
                ph = ((t / 3.2) + k / 5) % 1.0
                rad = SEAL_R + 30 + ph * 900
                a = int(115 * (1 - ph) * fade)
                d.ellipse((SEAL_C[0] - rad, SEAL_C[1] - rad, SEAL_C[0] + rad, SEAL_C[1] + rad),
                          outline=self.lab + (a,), width=5)
            frame.alpha_composite(lay)
        else:
            lay = Image.new("RGBA", (IW, IH), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            for x, y, r, v, c, ph in self.dots:
                yy = (y + v * t) % IH
                if 860 < yy < 1290:            # keep the words clear
                    continue
                xx = x + 12 * math.sin(ph + t * 1.3)
                d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=c + (int(95 * fade),))
            frame.alpha_composite(lay)

    @staticmethod
    def _put(frame, im, cx: float, top: float, alpha: float, scale: float = 1.0):
        from PIL import Image
        if alpha <= 0:
            return
        if scale != 1.0:
            im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
        if alpha < 1:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
        frame.alpha_composite(im, (int(cx - im.width / 2), int(top)))

    def frame(self, t: float):
        from . import art
        f = self.bg.copy()
        self._motif(f, t)
        self._put(f, self.badge, IW / 2, 250, _ease((t - 0.1) / 0.4))
        k = _back(t / 0.7)
        seal = self.seal.resize((SEAL_R * 2, SEAL_R * 2))
        self._put(f, seal, IW / 2, SEAL_C[1] - SEAL_R * max(k, 0.01), _ease(t / 0.3), max(k, 0.01))
        e = _ease((t - 0.45) / 0.4)
        self._put(f, self.kicker, IW / 2, 880 + 20 * (1 - e), e)
        y = 920
        for i, im in enumerate(self.titles):
            e = _ease((t - 0.6 - 0.15 * i) / 0.45)
            self._put(f, im, IW / 2, y + 36 * (1 - e), e)
            y += 122
        if self.sub:
            e = _ease((t - 1.0) / 0.4)
            self._put(f, self.sub, IW / 2, y + 44 + 16 * (1 - e), e)
        p = (t - 1.1) / 1.7
        if p > 0:
            im = art.image_progress(self.s["art"], round(min(1.0, p), 3), ART_SIZE, **self.art_kw)
            self._put(f, im, IW / 2, ART_TOP, 1.0)
        e = _ease((t - 2.4) / 0.4)
        self._put(f, self.swipe, IW / 2, ART_TOP + ART_SIZE + 26, e)
        return f.convert("RGB")


def render_intro(s: dict, path: Path, handle: str) -> Path:
    """The finished intro as a 4:5 still (for checking, and the grid's view of the Reel)."""
    im = Intro(s, handle).frame(INTRO_S)
    top = (IH - 1350) // 2 + 20
    path.parent.mkdir(parents=True, exist_ok=True)
    im.crop((0, top, IW, top + 1350)).save(path, "JPEG", quality=92)
    return path


def intro_segment(s: dict, handle: str, d: float, out: Path) -> Path:
    """The intro as its own video segment, frame by frame."""
    import subprocess
    from . import weekly_reel as wr
    intro = Intro(s, handle)
    proc = wr._encode(["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{IW}x{IH}", "-framerate", str(wr.FPS),
                       "-i", "-"], d, out, stdin=subprocess.PIPE)
    try:
        for i in range(int(d * wr.FPS) + 2):
            proc.stdin.write(intro.frame(i / wr.FPS).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed on the special's intro")
    return out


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
    from . import art
    for s in load()["specials"]:
        try:
            resolve(s)
            theme_of(s)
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
