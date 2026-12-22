"""Island Almanac "Trivia Tuesday": one island question a week as a Reel.

The question and three choices, a five-second countdown, the right choice marked, then the story behind it.
Questions live in almanac_data/trivia.json by date. The choices are also a poll in the caption, so the
caption never gives the answer away. The music is a song from our own library, cut so its drop lands on the
answer, with ticks for the countdown and a bell."""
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
COUNT, SHOW_S, ANS_S = 5, 1.8, 7.0                 # count down from, mark the answer, tell the story
ASK_BEATS, COUNT_BEATS = 6, 2                       # beats to read the question; beats per count
COVER_MS = 2300                                     # question and choices up, countdown not started

# Quiz songs. 'party', 'sunny' and 'dance' come from islandmorning/music/ (Pixabay Content License); the rest are
# public domain (CC0), kept apart in islandmorning/trivia_music/ so the daily Reels never use them. The Reel keeps the song's time:
# it opens on a lively stretch ('open'), counts down over the bars before the song's drop, and marks the
# answer on the drop itself. bpm, open and drop (seconds) were measured from each file; 'bell' is in its key.
SONGS = {
    "party": dict(file="krasnoshchok-reels-reels-music-642434.mp3", bpm=125, open=20.30, drop=16.46, bell=2),
    "sunny": dict(file="sigmamusicart-summer-background-music-310177.mp3", bpm=100, open=24.02, drop=19.22, bell=5),
    "dance": dict(file="iepmusic-reel-reels-music-641798.mp3", bpm=130, open=14.10, drop=28.87, bell=2, thin=True),
    # CC0: Kevin MacLeod, FreePD.com
    "city": dict(file="kevin-macleod-city-sunshine.mp3", bpm=170, open=33.90, drop=22.61, bell=0, ask=8, count=3),
}


class Clock:
    """When things happen, in seconds, on the song's beat."""

    def __init__(self, song: dict):
        b = 60 / song["bpm"]
        self.beat, self.ask, self.count = b, song.get("ask", ASK_BEATS) * b, song.get("count", COUNT_BEATS) * b
        self.reveal = self.ask + COUNT * self.count
        self.slide = self.reveal + round(SHOW_S / b) * b
        self.total = self.slide + ANS_S


def song_for(q: dict) -> dict:
    return SONGS[q.get("music") or load()["music"]]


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
    if (q.get("music") or load()["music"]) not in SONGS:
        raise ValueError(f"{q['key']}: no song named {q.get('music')}")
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
    def __init__(self, q: dict, clock: Clock):
        from PIL import Image
        from .render import SS, font, gradient, hexrgb, mix, wrap
        self.q, self.k, self.right, self.c = q, clock, "ABC".index(q["answer"]), hexrgb(CREAM)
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
        if t >= self.k.ask:
            left = COUNT - (t - self.k.ask) / self.k.count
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
        if t < self.k.reveal:
            return self.ask(t)
        if t < self.k.slide:
            return self.reveal(t - self.k.reveal)
        k, a = _ease((t - self.k.slide) / 0.4), self.answer(t - self.k.slide)    # the answer slides in like a swipe
        if k >= 1:
            return a
        f, x = Image.new("RGB", (W, H)), int(W * k)
        f.paste(self.reveal(SHOW_S), (-x, 0))
        f.paste(a, (W - x, 0))
        return f


# ---- music ----------------------------------------------------------------------------------
def soundtrack(song: dict, k: Clock):
    """The song cut to the clock, with countdown ticks and a bell on the answer."""
    import numpy as np
    from .music import MUSIC_DIR, SR, _hz
    src = next(d / song["file"] for d in (MUSIC_DIR, C.PKG / "trivia_music") if (d / song["file"]).exists())
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "f32le", "-ac", "2",
                          "-ar", str(SR), "-"], check=True, capture_output=True).stdout
    x = np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
    n, at = round(k.total * SR), lambda s: round(s * SR)

    def cut(start, seconds):
        """A stretch of the song with 8 ms ramps, so joins on the beat don't click."""
        i, pad = at(start), at(0.008)
        c = x[i - pad: i + at(seconds)].copy()
        c[:pad] *= np.linspace(0, 1, pad)[:, None]
        c[-pad:] *= np.linspace(1, 0, pad)[:, None]
        return c, pad

    def put(sig, t, gain=1.0, pad=0):
        i = max(0, at(t) - pad)
        sig = sig[pad:] if at(t) < pad else sig
        sig = sig[: n - i]
        out[i: i + len(sig)] += gain * (sig if sig.ndim == 2 else sig[:, None])

    out = np.zeros((n, 2))
    c, pad = cut(song["open"], k.ask)
    put(c, 0, 1.0, pad)
    c, pad = cut(song["drop"] - COUNT * k.count, COUNT * k.count)
    if song.get("thin"):                             # no break in the song: take its bass out until the answer
        f = np.fft.rfftfreq(len(c), 1 / SR)
        c = np.fft.irfft(np.fft.rfft(c, axis=0) * (1 / (1 + (350 / np.maximum(f, 1)) ** 4))[:, None], len(c), axis=0)
    put(c, k.ask, 0.8, pad)
    c, pad = cut(song["drop"], k.total - k.reveal)
    put(c, k.reveal, 1.0, pad)
    out /= np.abs(out).max()

    def tone(freqs, dur, decay):
        t = np.arange(at(dur)) / SR
        return sum(np.sin(2 * np.pi * f * t) * a for f, a in freqs) * np.minimum(1, t / 0.002) * np.exp(-t / decay)
    per = round(k.count / k.beat)
    for i in range(COUNT * per):                     # tick, tock on the beat
        hi = i % per == 0
        put(tone([(1900 if hi else 1450, 1), (2850 if hi else 2175, 0.4)], 0.07, 0.014), k.ask + i * k.beat, 0.4 if hi else 0.28)
    for i, up in enumerate((0, 12)):                 # ding, ding!
        f = _hz(84 + song["bell"] + up)
        put(tone([(f, 1), (2.76 * f, 0.3)], 1.4, 0.35), k.reveal + i * k.beat / 2, 0.16)
    t = np.arange(n) / SR
    out *= (np.minimum(1, t / 0.01) * np.minimum(1, (k.total - t) / 1.2).clip(0, 1))[:, None]
    return np.tanh(out * 1.1) * 0.9


def _write_wav(x, path: Path) -> Path:
    import wave
    import numpy as np
    from .music import SR
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return path


# ---- the Reel -------------------------------------------------------------------------------
def render(q: dict, day: dt.date, out_dir: Path) -> Path:
    """Stills of each stage (for checking) and the Reel with its music."""
    check(q)
    out_dir.mkdir(parents=True, exist_ok=True)
    song = song_for(q)
    k = Clock(song)
    s = Slides(q, k)
    for name, t in (("1-question", COVER_MS / 1000), ("2-countdown", k.ask + 2.4 * k.count),
                    ("3-reveal", k.slide - 0.1), ("4-answer", k.total)):
        s.frame(t).save(out_dir / f"{name}.jpg", quality=92)
    track = _write_wav(soundtrack(song, k), out_dir / "music.wav")
    mp4 = out_dir / "trivia.mp4"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-framerate", str(FPS), "-i", "-", "-i", str(track), "-t", f"{k.total}",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", str(mp4)],
                         stdin=subprocess.PIPE)
    held: dict[str, bytes] = {}                    # nothing moves in these two stretches
    try:
        for i in range(round(k.total * FPS)):
            t = i / FPS
            still = "reveal" if k.reveal + 0.4 < t < k.slide else "answer" if t > k.slide + 2 else None
            b = held.get(still) or s.frame(t).tobytes()
            if still:
                held[still] = b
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
