"""Island Almanac "What Could Have Been": one Reel a month on an island plan that never happened.

The old plan draws itself in like a blueprint, fades as it fails, then today's view comes up under it.
Entries live in almanac_data/could_have.json by date (first Wednesdays) and post only once approved."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from . import config as C
from .thursday import _down, _ease, _fade, _layer, _segment

DATA = C.PKG / "almanac_data" / "could_have.json"
PICS = C.PKG / "could_have"
W, H, M = 1080, 1920, 84
BG, BG2, CREAM, INK, LABEL, AMBER = "#2B5C8A", "#173B60", "#F8F4EA", "#14304D", "#2B5C8A", "#F0A04B"
TOP = 218                          # where the plan's sheet starts
DURS = (3.6, 7.0, 6.5, 7.5)        # title, then the three cards
COVER_MS = 3000                    # the finished title
MAX_TEXT = 170


def load() -> dict:
    return json.loads(DATA.read_text())


def for_day(day: dt.date) -> dict | None:
    return next((p for p in load()["plans"] if p["date"] == day.isoformat()), None)


def due(now: dt.datetime, state_posted: str | None = None, slack_hours: float = 3.0) -> dict | None:
    p = for_day(now.date())
    if not p or p.get("approved") is not True or state_posted == now.date().isoformat():
        return None
    hh, mm = (int(x) for x in load().get("post_at", "17:00").split(":"))
    start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return p if start - dt.timedelta(minutes=10) <= now <= start + dt.timedelta(hours=slack_hours) else None


def check(p: dict) -> None:
    from .thursday import _special_dates
    d = dt.date.fromisoformat(p["date"])
    if d.weekday() != 2 or d.day > 7:
        raise ValueError(f"{p['key']}: {p['date']} isn't a first Wednesday")
    if p["date"] in _special_dates():
        raise ValueError(f"{p['key']}: {p['date']} is a special day")
    if len(p["cards"]) != 3 or any(len(c["text"]) > MAX_TEXT or not c["source"] for c in p["cards"]):
        raise ValueError(f"{p['key']}: needs three sourced cards of up to {MAX_TEXT} characters")
    if not all((PICS / p[k]).is_file() for k in ("plan", "now")):
        raise ValueError(f"{p['key']}: a picture is missing")
    if not p.get("urls") or len(caption(p)) > 2200:
        raise ValueError(f"{p['key']}: needs source addresses and a caption under 2,200 characters")


def check_all() -> list[str]:
    probs = []
    for p in load()["plans"]:
        try:
            check(p)
        except (ValueError, KeyError) as ex:
            probs.append(str(ex))
    return probs


class Slides:
    def __init__(self, p: dict, handle: str):
        from PIL import Image, ImageChops
        from . import art
        from .render import SS, font, gradient, hexrgb, mix, wrap
        self.cream, amber, ink = hexrgb(CREAM), hexrgb(AMBER), hexrgb(INK)
        self.bg = gradient((W * SS, H * SS), BG, BG2, scale=SS).resize((W, H), Image.LANCZOS).convert("RGBA")
        self.ink = Image.open(PICS / p["plan"]).convert("L")
        self.ph = self.ink.height
        now = Image.open(PICS / p["now"]).convert("RGB").resize((W, self.ph)).convert("RGBA")
        edge = Image.new("L", (1, self.ph))             # the picture melts into the blue, top and bottom
        edge.putdata([int(255 * min(1, y / 70, (self.ph - 1 - y) / 110)) for y in range(self.ph)])
        now.putalpha(edge.resize((W, self.ph)))
        self.now, self._mul = now, ImageChops.multiply

        def layer(fn):
            L = _layer()
            fn(L)
            return _down(L)

        def head(L, i):
            seal = art.seal(70 * SS, ring=False, navy=CREAM, sand=BG, accent=AMBER)
            L.img.paste(seal, (M * SS, 110 * SS), seal)
            L.text((M + 86, 146), "WHAT COULD HAVE BEEN", font("sans-sb", 29), self.cream, anchor="ls", tracking=4)
            L.text((M + 86, 182), "Island Almanac", font("serif-it", 32), self.cream, anchor="ls")
            s, f = f"{i} OF 3", font("sans-sb", 25)
            w = L.width(s, f, 2.5) + 52
            L.rrect((W - M - w, 118, W - M, 174), 28, fill=self.cream)
            L.text((W - M - 26, 155), s, f, ink, anchor="rs", tracking=2.5)
            L.text((W / 2, 1815), handle, font("sans-md", 29), self.cream, anchor="ms")

        def panel(L, c):
            top, bottom, x = 1245, 1745, M + 20
            L.rrect((M - 24, top, W - M + 24, bottom), 36, fill=self.cream)
            L.circle((x + 10, top + 62), 10, amber)
            L.text((x + 36, top + 72), c["label"].upper(), font("sans-sb", 28), hexrgb(LABEL), anchor="ls", tracking=3)
            for ts in (56, 52, 48, 44):
                f = font("serif", ts)
                lines = wrap(L, c["text"], f, W - 2 * x, 9)
                if top + 150 + ts * 1.27 * (len(lines) - 1) < bottom - 95:
                    break
            for k, ln in enumerate(lines):
                L.text((x, top + 150 + ts * 1.27 * k), ln, f, ink, anchor="ls")
            L.text((x, bottom - 36), "\u2014 " + c["source"], font("serif-it", 28), mix(INK, CREAM, 0.3), anchor="ls")

        self.heads = [layer(lambda L, i=i: head(L, i)) for i in (1, 2, 3)]
        self.panels = [layer(lambda L, c=c: panel(L, c)) for c in p["cards"]]

        def t2(L):
            L.text((W / 2, 965), "Have Been", font("serif-it", 158), self.cream, anchor="ms")
            L.line((W / 2 - 60, 1040), (W / 2 + 60, 1040), amber, 5)

        def tag(L):
            L.rrect((M + 40, 1120, W - M - 40, 1390), 36, fill=self.cream)
            for k, s in enumerate(("Island plans that", "never happened")):
                L.text((W / 2, 1236 + 78 * k), s, font("serif", 58), ink, anchor="ms")

        def foot(L):
            L.text((W / 2, 1510), p["title"].upper(), font("sans-sb", 34), self.cream, anchor="ms", tracking=4)
            L.text((W / 2, 1815), handle, font("sans-md", 29), self.cream, anchor="ms")

        self.intro = [layer(f) for f in (lambda L: L.text((W / 2, 800), "What Could", font("serif-md", 158),
                                                          self.cream, anchor="ms"), t2, tag, foot)]
        self.seal = art.seal(260 * SS, ring=True, navy=CREAM, sand=BG, accent=AMBER).resize((260, 260), Image.LANCZOS)

    def sheet(self, drawn: float, strength: float):
        """The plan, drawn in from the top like ink running down the paper."""
        from PIL import Image
        a = self.ink.point(lambda v: int(v * strength))
        if drawn < 1:
            e = int(max(0, drawn) * (self.ph + 160))
            m = Image.new("L", (1, self.ph))
            m.putdata([max(0, min(255, int((e - y) * 255 / 160))) for y in range(self.ph)])
            a = self._mul(a, m.resize((W, self.ph)))
        im = Image.new("RGBA", (W, self.ph), self.cream + (0,))
        im.putalpha(a)
        return im

    def frame(self, i: int, t: float):
        from PIL import Image
        f = self.bg.copy()
        if i == 0:
            big = self.sheet(t / 2.2, 0.2).resize((1740, round(1740 * self.ph / W)), Image.BILINEAR)
            f.alpha_composite(big.crop((330, 0, 330 + W, big.height)), (0, 150))
            f.alpha_composite(_fade(self.seal, _ease(t / 0.4)), (W // 2 - 130, 330))
            for im, t0, dy in zip(self.intro, (0.4, 0.6, 1.0, 1.3), (40, 40, 30, 16)):
                e = _ease((t - t0) / 0.45)
                if e > 0:
                    f.alpha_composite(_fade(im, e), (0, int(dy * (1 - e))))
            return f.convert("RGB")
        if i == 1:
            f.alpha_composite(self.sheet(t / 2.6, 1), (0, TOP))
        elif i == 2:
            f.alpha_composite(self.sheet(1, 1 - 0.62 * _ease((t - 0.8) / 2.2)), (0, TOP))
        else:
            e = _ease((t - 0.7) / 2.4)
            f.alpha_composite(_fade(self.now, e), (0, TOP))
            f.alpha_composite(self.sheet(1, 0.38 + 0.47 * e), (0, TOP))
        f.alpha_composite(self.heads[i - 1])
        e = _ease((t - 0.2) / 0.55)
        f.alpha_composite(_fade(self.panels[i - 1], e), (0, int(90 * (1 - e))))
        return f.convert("RGB")


def render(p: dict, day: dt.date, out_dir: Path, handle: str) -> Path:
    from . import weekly_reel as wr
    check(p)
    out_dir.mkdir(parents=True, exist_ok=True)
    s = Slides(p, handle)
    segs = []
    for i, d in enumerate(DURS):
        last = s.frame(i, 99)
        last.save(out_dir / f"{i:02d}.jpg", quality=92)
        segs.append(_segment(lambda t, i=i, last=last: last if t > 3.3 else s.frame(i, t), d, out_dir / f"seg-{i:02d}.mp4"))
    return wr.join(segs, list(DURS), day, out_dir / "could-have.mp4")


def caption(p: dict) -> str:
    return "\n\n".join(p["caption"] + ["More island stories at islandalmanac.com (link in bio)\n"
                                       "#marthasvineyard #chappaquiddick #mvhistory #islandalmanac"])
