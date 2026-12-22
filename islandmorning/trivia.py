"""Island Almanac "Trivia Tuesday": one island question a week as a Reel.

The question and three choices, a five-second countdown, the right choice marked, then the story behind it.
Questions live in almanac_data/trivia.json by date. The choices are also a poll in the caption, so the
caption never gives the answer away. The music is composed here to the Reel's own clock: a bouncy opening,
ticks for the countdown, a bell on the answer."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

from . import config as C
from .thursday import _down, _ease, _fade, _layer

DATA = C.PKG / "almanac_data" / "trivia.json"
W, H, M, FPS = 1080, 1920, 84, 30
BG, BG2, CREAM, INK, GOLD, GREEN = "#1D5570", "#0B2A3D", "#F8F4EA", "#0D2F42", "#F4BE4F", "#2E8B62"
ASK_S, COUNT, SHOW_S, ANS_S = 3.0, 5, 1.8, 7.0      # read, count down, mark the answer, tell the story
REVEAL = ASK_S + COUNT
SLIDE = REVEAL + SHOW_S
TOTAL = SLIDE + ANS_S
COVER_MS = 2700                                     # question and choices up, countdown not started
MAX_STORY = 200


def load() -> dict:
    return json.loads(DATA.read_text())


def for_day(day: dt.date) -> dict | None:
    return next((q for q in load()["questions"] if q["date"] == day.isoformat()), None)


def due(now: dt.datetime, state_posted: str | None = None, slack_hours: float = 3.0) -> dict | None:
    q = for_day(now.date())
    if not q or q.get("approved") is not True or state_posted == now.date().isoformat():
        return None
    hh, mm = (int(x) for x in load().get("post_at", "17:00").split(":"))
    start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return q if start - dt.timedelta(minutes=10) <= now <= start + dt.timedelta(hours=slack_hours) else None


def check(q: dict) -> None:
    from . import art
    from .publish import poll_json
    from .thursday import _special_dates
    if dt.date.fromisoformat(q["date"]).weekday() != 1:
        raise ValueError(f"{q['key']}: {q['date']} isn't a Tuesday")
    if q["date"] in _special_dates():
        raise ValueError(f"{q['key']}: {q['date']} is a special day")
    if len(q["options"]) != 3 or q["answer"] not in "ABC":
        raise ValueError(f"{q['key']}: needs three options and an answer of A, B or C")
    poll_json(q["options"])
    if len(q["story"]) > MAX_STORY:
        raise ValueError(f"{q['key']}: story is over {MAX_STORY} characters")
    if q["art"] not in art.DRAWINGS or not (q.get("source") and q.get("url")):
        raise ValueError(f"{q['key']}: needs a known drawing, a source and its address")


def check_all() -> list[str]:
    probs = []
    for q in load()["questions"]:
        try:
            check(q)
        except (ValueError, KeyError) as ex:
            probs.append(str(ex))
    return probs


# ---- drawing --------------------------------------------------------------------------------
class Slides:
    def __init__(self, q: dict):
        from PIL import Image
        from .render import SS, font, gradient, hexrgb, mix, wrap
        self.q, self.right, self.c = q, "ABC".index(q["answer"]), hexrgb(CREAM)
        c = self.c
        bg = gradient((W * SS, H * SS), BG, BG2, scale=SS).resize((W, H), Image.LANCZOS).convert("RGBA")

        def layer(fn):
            L = _layer()
            fn(L)
            return _down(L)

        def chrome(L, pill):
            from . import art
            seal = art.seal(70 * SS, ring=False, navy=CREAM, sand=BG, accent=GOLD)
            L.img.paste(seal, (M * SS, 140 * SS), seal)
            L.text((M + 86, 176), "ISLAND ALMANAC", font("sans-sb", 24), c, anchor="ls", tracking=4)
            L.text((M + 86, 208), "Martha\u2019s Vineyard", font("serif-it", 26), c, anchor="ls")
            f = font("sans-sb", 20)
            w = L.width(pill, f, 2.5) + 44
            L.rrect((W - M - w, 152, W - M, 200), 24, fill=hexrgb(GOLD))
            L.text((W - M - 22, 184), pill, f, hexrgb(INK), anchor="rs", tracking=2.5)

        def ask(L):
            chrome(L, "TRIVIA")
            a, b = font("serif-md", 118), font("serif-it", 118)
            wa = L.width("Trivia ", a)
            x = (W - wa - L.width("Tuesday", b)) / 2
            L.text((x, 390), "Trivia ", a, c, anchor="ls")
            L.text((x + wa, 390), "Tuesday", b, hexrgb(GOLD), anchor="ls")
            for size in (68, 62, 56, 50):
                f = font("serif", size)
                lines = wrap(L, q["q"], f, W - 2 * M, 5)
                if len(lines) <= 3:
                    break
            y = 540
            for ln in lines:
                L.text((W / 2, y), ln, f, c, anchor="ms")
                y += size * 1.3

        def option(i, right):
            def draw(L):
                y, ink = 830 + i * 176, CREAM if right else INK
                L.rrect((M, y, W - M, y + 146), 40, fill=hexrgb(GREEN if right else CREAM))
                L.circle((M + 82, y + 73), 40, hexrgb(ink))
                L.text((M + 82, y + 88), "ABC"[i], font("sans-sb", 40), hexrgb(GREEN if right else CREAM), anchor="ms")
                L.text((M + 156, y + 92), q["options"][i], font("serif-md", 54), hexrgb(ink), anchor="ls")
                if right:
                    x = W - M - 90
                    L.line((x - 26, y + 75), (x - 6, y + 96), c, 9)
                    L.line((x - 6, y + 96), (x + 30, y + 50), c, 9)
            return layer(draw)

        def head(L):
            chrome(L, "THE ANSWER")
            text = q.get("head") or q["options"][self.right]
            for size in (88, 78, 68):
                f = font("serif-md", size)
                lines = wrap(L, text, f, 520, 4)
                if len(lines) <= 3 and all(L.width(ln, f) <= 540 for ln in lines):
                    break
            y = 552 - (len(lines) - 1) * size * 0.59
            for ln in lines:
                L.text((M, y), ln, f, c, anchor="ls")
                y += size * 1.18

        def card(L):
            top, P = 860, M + 36
            f = font("serif", 56)
            lines = wrap(L, q["story"], f, W - 2 * P, 9)
            foot = top + 205 + 74 * len(lines)
            L.rrect((M - 24, top, W - M + 24, foot + 90), 36, fill=c)
            L.circle((P + 10, top + 74), 10, hexrgb(GOLD))
            L.text((P + 36, top + 84), q["town"].upper(), font("sans-sb", 22), hexrgb("#1E5F7A"), anchor="ls", tracking=3)
            y = top + 180
            for ln in lines:
                L.text((P, y), ln, f, hexrgb(INK), anchor="ls")
                y += 74
            L.line((P, foot), (P + 80, foot), hexrgb(GOLD), 4)
            L.text((P, foot + 50), "\u2014 " + q["source"], font("serif-it", 28), mix(INK, CREAM, 0.35), anchor="ls")

        self.base = bg.copy()
        self.base.alpha_composite(layer(ask))
        self.plain = [option(i, False) for i in range(3)]
        self.marked = option(self.right, True)
        self.nums = {n: layer(lambda L, n=n: L.text((W / 2, 1502), str(n), font("serif-md", 92), c, anchor="ms"))
                     for n in range(1, COUNT + 1)}
        self.abase = bg.copy()
        self.abase.alpha_composite(layer(head))
        self.card = layer(card)

    def _ring(self, frac: float):
        from PIL import Image, ImageDraw
        from .render import hexrgb
        s = 3
        im = Image.new("RGBA", (180 * s, 180 * s), (0, 0, 0, 0))
        d, box = ImageDraw.Draw(im), (10 * s, 10 * s, 170 * s, 170 * s)
        d.arc(box, 0, 360, (*self.c[:3], 60), 10 * s)
        if frac > 0:
            d.arc(box, -90, -90 + 360 * frac, hexrgb(GOLD), 10 * s)
        return im.resize((180, 180), Image.LANCZOS)

    def ask(self, t: float):
        f = self.base.copy()                       # the question is up from the first frame
        for i, o in enumerate(self.plain):
            e = _ease((t - 0.5 - 0.3 * i) / 0.45)
            if e > 0:
                f.alpha_composite(_fade(o, e), (0, int(50 * (1 - e))))
        if t >= ASK_S:
            left = COUNT - (t - ASK_S)
            f.alpha_composite(self._ring(max(0.0, left) / COUNT), (W // 2 - 90, 1382))
            f.alpha_composite(self.nums[max(1, min(COUNT, int(-(-left // 1))))])
        return f.convert("RGB")

    def reveal(self, t: float):
        f, e = self.base.copy(), _ease(t / 0.35)
        for i, o in enumerate(self.plain):
            if i == self.right:
                f.alpha_composite(o)
                f.alpha_composite(_fade(self.marked, e))
            else:
                f.alpha_composite(_fade(o, 1 - 0.68 * e))
        return f.convert("RGB")

    def answer(self, t: float):
        from . import art
        f, e = self.abase.copy(), _ease((t - 0.1) / 0.55)
        if e > 0:
            f.alpha_composite(_fade(self.card, e), (0, int(90 * (1 - e))))
        p = (t - 0.2) / 1.6
        if p > 0:
            f.alpha_composite(art.image_progress(self.q["art"], round(min(1.0, p), 3), 400, navy=CREAM, accent=GOLD),
                              (W - M - 390, 350))
        return f.convert("RGB")

    def frame(self, t: float):
        from PIL import Image
        if t < REVEAL:
            return self.ask(t)
        if t < SLIDE:
            return self.reveal(t - REVEAL)
        k, a = _ease((t - SLIDE) / 0.4), self.answer(t - SLIDE)    # the answer slides in like a swipe
        if k >= 1:
            return a
        f, x = Image.new("RGB", (W, H)), int(W * k)
        f.paste(self.reveal(SHOW_S), (-x, 0))
        f.paste(a, (W - x, 0))
        return f


# ---- music ----------------------------------------------------------------------------------
def compose(seed: int):
    """A small quiz-show tune at 120 beats a minute, so every beat lands on the Reel's clock."""
    import numpy as np
    from .music import KEYS, SR, _bass, _env, _hz, _marimba, _reverb
    rng = np.random.default_rng(seed)
    key = [KEYS[k] for k in ("C", "D", "Eb", "F")][(seed // 7) % 4]
    n = int(SR * TOTAL)
    tune, drums = np.zeros(n + 4 * SR), np.zeros(n + 4 * SR)

    def put(bus, sig, at, gain):
        i = int(round(at * SR))
        bus[i:i + len(sig)] += gain * sig

    def tone(freqs, dur, decay):
        t = np.arange(int(SR * dur)) / SR
        return sum(np.sin(2 * np.pi * f * t) * a for f, a in freqs) * _env(len(t), 0.002, decay)

    def noise(dur, decay, bright=True):
        x = rng.standard_normal(int(SR * dur))
        return (np.diff(x, prepend=0) if bright else np.convolve(x, np.ones(6) / 6, "same")) * _env(len(x), 0.001, decay)

    def kick():
        t = np.arange(int(SR * 0.25)) / SR
        return np.sin(2 * np.pi * (50 * t + 90 * 0.03 * (1 - np.exp(-t / 0.03)))) * _env(len(t), 0.001, 0.09)

    def bell(m):
        f = _hz(m)
        return tone([(f, 1), (2.76 * f, 0.45), (5.4 * f, 0.2)], 1.8, 0.45)

    def stab(root, minor, at, gain=0.2):
        for iv in (0, 3 if minor else 4, 7, 12):
            f = _hz(key + root + iv)
            put(tune, tone([(f, 1), (2 * f, 0.5), (3 * f, 0.3), (4 * f, 0.12)], 0.4, 0.13), at, gain)

    def groove(start, chords, riff):
        """One chord a second: bass on the beat, chords off it, a marimba hook on top."""
        for s, (root, minor) in enumerate(chords):
            at = start + s
            put(tune, _bass(_hz(key - 24 + root), 0.45), at, 0.6)
            put(tune, _bass(_hz(key - 24 + root + 7), 0.45), at + 0.5, 0.45)
            for off in (0.25, 0.75):
                stab(root, minor, at + off, 0.11)
            third = 3 if minor else 4
            for e, deg in enumerate(riff[s % len(riff)]):
                if deg is not None:
                    note = key + root + [0, third, 7, 12, 12 + third][deg]
                    put(tune, _marimba(_hz(note + (12 if note < 67 else 0)), 0.5, 0.9), at + e * 0.25, 0.42)
            put(drums, kick(), at, 0.8)
            put(drums, noise(0.18, 0.05, False), at + 0.5, 0.5)          # clap
            for h in range(4):
                put(drums, noise(0.05, 0.014), at + h * 0.25, 0.10 if h % 2 else 0.06)

    I, vi, IV, V = (0, False), (9, True), (5, False), (7, False)
    hooks = [[[2, 3, None, 4], [3, None, 2, 1]], [[0, 1, 2, 3], [None, 4, 3, 2]], [[4, None, 3, 2], [3, 4, None, 3]]]
    hook = hooks[seed // 7 % len(hooks)]
    groove(0.0, [I, IV, V], hook)
    for s in range(COUNT):                         # the countdown: tick-tock, a line that climbs each second
        at, low = ASK_S + s, key - 12 + [0, 1, 3, 5, 7][s]
        for k in range(4):
            put(tune, _marimba(_hz(low + (12 if k % 2 else 0)), 0.3, 0.7), at + k * 0.25, 0.34)
        put(drums, tone([(1900, 1), (2850, 0.4)], 0.07, 0.014), at, 0.55)
        put(drums, tone([(1450, 1), (2175, 0.4)], 0.07, 0.014), at + 0.5, 0.4)
        put(drums, kick(), at, 0.55)
    for k in range(8):                             # a quick roll into the answer
        put(drums, noise(0.08, 0.03, False), REVEAL - 0.5 + k / 16, 0.10 + 0.035 * k)
    put(tune, bell(key + 24), REVEAL, 0.40)          # ding, ding!
    put(tune, bell(key + 28), REVEAL + 0.25, 0.42)
    put(drums, noise(1.2, 0.3), REVEAL, 0.10)
    groove(REVEAL, [I, vi, IV, V, I, vi, V], hook)
    end = REVEAL + 7
    stab(0, False, end, 0.30)
    put(tune, _bass(_hz(key - 24), 1.5), end, 0.8)
    put(tune, bell(key + 24), end, 0.35)
    put(drums, kick(), end, 0.8)
    mix = _reverb(tune[:n], rng, 0.9, 0.12) + 0.55 * drums[:n]
    mix = np.tanh(1.1 * mix / np.abs(mix).max() * 1.4)
    t = np.arange(n) / SR
    mix *= np.minimum(1, t / 0.01) * np.minimum(1, (TOTAL - t) / 0.8).clip(0, 1)
    return (0.85 * mix / np.abs(mix).max()).astype(np.float32)


# ---- the Reel -------------------------------------------------------------------------------
def render(q: dict, day: dt.date, out_dir: Path) -> Path:
    """Stills of each stage (for checking) and the Reel with its music."""
    from . import music
    check(q)
    out_dir.mkdir(parents=True, exist_ok=True)
    s = Slides(q)
    for name, t in (("1-question", COVER_MS / 1000), ("2-countdown", 5.4), ("3-reveal", SLIDE - 0.1), ("4-answer", TOTAL)):
        s.frame(t).save(out_dir / f"{name}.jpg", quality=92)
    track = music.write_wav(compose(day.toordinal()), out_dir / "music.wav")
    mp4 = out_dir / "trivia.mp4"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-framerate", str(FPS), "-i", "-", "-i", str(track), "-t", f"{TOTAL}",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(mp4)],
                         stdin=subprocess.PIPE)
    held: dict[str, bytes] = {}                    # nothing moves in these two stretches
    try:
        for i in range(round(TOTAL * FPS)):
            t = i / FPS
            k = "reveal" if REVEAL + 0.4 < t < SLIDE else "answer" if t > SLIDE + 2 else None
            b = held.get(k) or s.frame(t).tobytes()
            if k:
                held[k] = b
            p.stdin.write(b)
    finally:
        p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed on the trivia Reel")
    return mp4


def caption(q: dict) -> str:
    """The question comes first (it heads the poll); the answer is only in the Reel."""
    return "\n".join([f"Trivia Tuesday: {q['q']}", "", "Make your guess before the countdown ends. The answer is in the Reel.",
                      "", "An island story for every day at islandalmanac.com (link in bio)",
                      "#marthasvineyard #triviatuesday #mvhistory #islandalmanac"])
