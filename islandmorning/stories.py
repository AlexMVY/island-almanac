"""Island Almanac's Instagram Story series: Stories only, never Reels or feed posts.

The Weekend Almanac (Fridays): this weekend's sunsets, high tides at the four harbors, and one story from the
weekend in island history, as three short videos that share one song without a break.
Where on Island (Wednesdays): a close-up of a drawing in the morning, the whole place and its story at 5 PM.
Then & Now (every other Saturday): an old photo gives way to a recent one. These videos are made ahead of time by
tools/then_now.py and kept in then_now/.
What they show, and whether they may post, is in almanac_data/stories.json."""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import re
import subprocess
from pathlib import Path

from . import config as C
from .thursday import _curly, _ease, _special_dates

DATA = C.PKG / "almanac_data" / "stories.json"
MUSIC = C.PKG / "story_music"          # public domain (CC0), from FreePD.com; no other post uses these songs
THEN_NOW = C.PKG / "then_now"         # finished videos, made by tools/then_now.py
W, H, M, FPS = 1080, 1920, 84, 30
TOP = 250                              # Instagram's own bar covers the top of a Story
CREAM, NAVY, GOLD, RUST = "#F8F4EA", "#0D2F42", "#F4BE4F", "#A8432B"
SAND1, SAND2 = "#F7D889", "#E8A63F"    # Where on Island
HARBORS = {"Edgartown": "8448558", "Oak Bluffs": "8448208", "Vineyard Haven": "8448157", "Menemsha": "8448725"}
SECONDS = {"sunsets": 6.0, "tides": 9.0, "story": 8.0, "ask": 8.0, "answer": 9.0}
MOVE_S = 1.8                           # the sun sets or the drawing draws itself, then the frame holds still
SLACK_H = 3.5                          # how late a post may still go out
DAY = dt.timedelta(days=1)
# sky, glow, sea, sun: the Weekend Almanac's colours follow the season
WINTER, LATE_WINTER = ("#1D3557", "#8E7FA8", "#14263F", "#F6CF7A"), ("#4A2545", "#D77A8B", "#34183A", "#FFD08A")
SUMMER, FALL = ("#1F5C70", "#F0905A", "#123E50", "#FFD35C"), ("#5A2A27", "#D98A3A", "#3B1D1E", "#F7C04F")


def palette(day: dt.date) -> tuple:
    m = day.month
    return WINTER if m in (12, 1) else LATE_WINTER if m <= 4 else SUMMER if m <= 8 else FALL


def load() -> dict:
    return json.loads(DATA.read_text())


# ---- what is due ----------------------------------------------------------------------------
def _in_window(now: dt.datetime, at: str) -> bool:
    hh, mm = (int(x) for x in at.split(":"))
    start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return start - dt.timedelta(minutes=10) <= now <= start + dt.timedelta(hours=SLACK_H)


def places_schedule(until: dt.date, data: dict | None = None) -> list[tuple[dt.date, dict]]:
    """(Wednesday, place) pairs from the start date, special days skipped."""
    w = (data or load())["where"]
    d, skip, out = dt.date.fromisoformat(w["start"]), _special_dates(), []
    while d <= until and len(out) < len(w["places"]):
        if d.isoformat() not in skip:
            out.append((d, w["places"][len(out)]))
        d += 7 * DAY
    return out


def place_for_day(day: dt.date) -> dict | None:
    return next((p for d, p in places_schedule(day) if d == day), None)


def then_now_for_day(day: dt.date, data: dict | None = None) -> str | None:
    """The Then & Now video whose turn it is on this day, if any. A null in the list keeps a Saturday empty."""
    s = (data or load())["thennow"]
    n, off = divmod((day - dt.date.fromisoformat(s["start"])).days, s["every_days"])
    return s["videos"][n] if off == 0 and 0 <= n < len(s["videos"]) else None


def due(now: dt.datetime, posted: dict, data: dict | None = None) -> tuple[str, list[str]] | None:
    """(series, frames still to post) at this moment, or None. `posted` is the state's record of frames
    already up today, so a run that broke off carries on where it stopped."""
    data, day = data or load(), now.date()
    done = posted.get("done", []) if posted.get("day") == day.isoformat() else []
    wk, wh = data["weekend"], data["where"]
    if day.weekday() == 4 and wk.get("approved") is True and day.isoformat() >= wk["start"] and _in_window(now, wk["post_at"]):
        left = [f for f in ("sunsets", "tides", "story") if f not in done]
        return ("weekend", left) if left else None
    if day.weekday() == 2 and wh.get("approved") is True and place_for_day(day):
        if _in_window(now, wh["ask_at"]) and "ask" not in done:
            return "where", ["ask"]
        if _in_window(now, wh["answer_at"]) and "ask" in done and "answer" not in done:
            return "where", ["answer"]                       # never an answer without its question
    tn = data["thennow"]
    key = then_now_for_day(day, data)
    if key and tn.get("approved") is True and _in_window(now, tn["post_at"]) and key not in done:
        return "thennow", [key]
    return None


# ---- the weekend's facts --------------------------------------------------------------------
def weekend_entry(sat: dt.date, data: dict | None = None) -> dict:
    """The story for the weekend: the hand-picked day's, else the other day's. Never a somber one."""
    from . import almanac, art
    wk = (data or load())["weekend"]
    first = sat + DAY if sat.isoformat() in wk["sunday_story"] else sat
    with almanac.CALENDAR.open() as f:
        rows = {r["date"]: r for r in csv.DictReader(f)}
    for d in (first, sat + DAY if first == sat else sat):
        r = rows[d.strftime("%m-%d")]
        if r["kind"] == "dated" and r["year"] and not almanac._somber(r):
            pic = art.place_for(r["text"], r["art"], r["town"])
            text = re.sub(r"\u2018(?=\d\ds?\b)", "\u2019", _curly(r["text"]))        # '78 takes an apostrophe
            return dict(r, day=d, text=text, art=pic if pic in art.DRAWINGS else "island",
                        town=r["town"].replace("Island-wide", "The Vineyard"))
    raise ValueError(f"no story fit for the weekend of {sat}")


def high_tides(sat: dt.date) -> dict[str, list[list[dt.datetime]]]:
    """NOAA's predicted high tides per harbor: [Saturday's, Sunday's]. Any harbor missing is an error."""
    from . import fetch
    out = {}
    for name, sid in HARBORS.items():
        rows = [t["time"] for t in fetch.tides(sid, sat, 2) if t["type"] == "H"]
        days = [[t for t in rows if t.date() == d] for d in (sat, sat + DAY)]
        if not all(days) or any(len(x) > 2 for x in days):
            raise fetch.FetchError(f"high tides for {name} look wrong: {rows}")
        out[name] = days
    return out


def sunset(day: dt.date) -> dt.datetime:
    from . import astro
    return astro.sun_times(day)["sunset"]


def sunset_note(sat: dt.date) -> str:
    a, b, last = sunset(sat), sunset(sat + DAY), sunset(sat - 7 * DAY)
    if a.utcoffset() != b.utcoffset():
        return f"Clocks go {'forward' if b.utcoffset() > a.utcoffset() else 'back'} an hour on Sunday"
    n = (a.hour * 60 + a.minute) - (last.hour * 60 + last.minute)
    if n == 0:
        return "The same time as last Saturday"
    return f"{abs(n)} minute{'s' if abs(n) > 1 else ''} {'later' if n > 0 else 'earlier'} than last Saturday"


def _clock(t: dt.datetime) -> str:
    return f"{t.hour % 12 or 12}:{t.minute:02d}"


def dates_label(sat: dt.date) -> str:
    sun = sat + DAY
    return f"{sat:%B} {sat.day} and {sun.day}" if sat.month == sun.month else f"{sat:%B} {sat.day} and {sun:%B} {sun.day}"


# ---- drawing --------------------------------------------------------------------------------
def _canvas(a: str, b: str):
    from PIL import ImageDraw
    from .render import SS, Canvas, gradient
    cv = Canvas(W, H, (0, 0, 0))
    cv.img = gradient((W * SS, H * SS), a, b, scale=SS).convert("RGB")
    cv.d = ImageDraw.Draw(cv.img)
    return cv


def _done(cv):
    from PIL import Image
    return cv.img.resize((W, H), Image.LANCZOS).convert("RGB")


def _head(cv, name: str, pill: str, fg: str, bg: str, acc: str, pilltext: str) -> None:
    from . import art
    from .render import SS, font, hexrgb
    seal = art.seal(76 * SS, ring=False, navy=fg, sand=bg, accent=acc)
    cv.img.paste(seal, (M * SS, (TOP - 10) * SS), seal)
    cv.text((M + 94, TOP + 26), name.upper(), font("sans-sb", 29), hexrgb(fg), anchor="ls", tracking=3.5)
    cv.text((M + 94, TOP + 64), "Island Almanac", font("serif-it", 32), hexrgb(fg), anchor="ls")
    f = font("sans-sb", 25)
    w = cv.width(pill, f, 2.5) + 52
    cv.rrect((W - M - w, TOP, W - M, TOP + 56), 28, fill=hexrgb(acc))
    cv.text((W - M - 26, TOP + 37), pill, f, hexrgb(pilltext), anchor="rs", tracking=2.5)


def _para(cv, s: str, x: float, y: float, sizes: tuple, width: float, room: float, fill) -> None:
    """Text at the largest size that fits the room; text too long for the smallest size is an error."""
    from .render import font, wrap
    for size in sizes:
        f = font("serif", size)
        lines = wrap(cv, s, f, width)
        if (len(lines) - 1) * size * 1.32 <= room:
            for ln in lines:
                cv.text((x, y), ln, f, fill, anchor="ls")
                y += size * 1.32
            return
    raise ValueError(f"text too long for the card: {s[:50]!r}")


def _card(cv, top: int, bottom: int, town: str, dot: str, label: str) -> int:
    from .render import font, hexrgb
    p = M + 36
    cv.rrect((M - 24, top, W - M + 24, bottom), 36, fill=hexrgb(CREAM))
    cv.circle((p + 10, top + 72), 10, hexrgb(dot))
    cv.text((p + 36, top + 82), town.upper(), font("sans-sb", 28), hexrgb(label), anchor="ls", tracking=3)
    return p


def _with_drawing(base, name: str, size: int, xy: tuple, navy: str, accent: str):
    """frame(t) for a still whose drawing draws itself."""
    from . import art

    def frame(t: float):
        f, p = base.copy(), min(1.0, max(0.0, (t - 0.2) / (MOVE_S - 0.2)))
        if p > 0:
            im = art.image_progress(name, round(p, 3), size, navy=navy, accent=accent)
            f.paste(im, xy, im)
        return f
    return frame


def sunsets(sat: dt.date):
    from PIL import Image, ImageDraw
    from .render import SS, font, hexrgb, mix
    sky, glow, sea, sun = palette(sat)
    cv, hz = _canvas(sky, glow), 1130
    _head(cv, "The Weekend Almanac", "1 OF 3", CREAM, sky, sun, sea)
    cv.text((M, 540), "This weekend\u2019s", font("serif-md", 112), hexrgb(CREAM), anchor="ls")
    cv.text((M, 670), "sunsets", font("serif-it", 132), hexrgb(sun), anchor="ls")
    cv.text((M, 750), dates_label(sat), font("sans-md", 38), hexrgb(CREAM), anchor="ls")
    above = _done(cv)
    cv.d.rectangle([0, hz * SS, W * SS, H * SS], fill=hexrgb(sea))
    for k, half in enumerate((200, 150, 95, 45)):              # the sun's track on the water
        y = hz + 34 + 30 * k
        pts = [((W / 2 - half + i) * SS, (y + 5 * math.sin(i / 13)) * SS) for i in range(2 * half + 1)]
        cv.d.line(pts, fill=hexrgb(sun), width=7 * SS, joint="curve")
    for x, day in ((W * .27, sat), (W * .73, sat + DAY)):
        cv.text((x, 1350), f"{day:%A}".upper(), font("sans-sb", 34), hexrgb(sun), anchor="ms", tracking=5)
        f, g, t = font("serif-md", 150), font("serif-it", 58), _clock(sunset(day))
        a, b = cv.width(t, f), cv.width(" pm", g)
        cv.text((x - (a + b) / 2, 1500), t, f, hexrgb(CREAM), anchor="ls")
        cv.text((x - (a + b) / 2 + a, 1500), " pm", g, hexrgb(CREAM), anchor="ls")
    cv.line((W / 2, 1315), (W / 2, 1510), mix(sea, CREAM, .35), 2)
    cv.text((W / 2, 1600), sunset_note(sat), font("serif-it", 42), hexrgb(CREAM), anchor="ms")
    below = _done(cv).crop((0, hz, W, H))
    r = 230
    ball = Image.new("L", (2 * r * 3,) * 2, 0)
    ImageDraw.Draw(ball).ellipse([0, 0, *ball.size], fill=255)
    ball = ball.resize((2 * r, 2 * r), Image.LANCZOS)

    def frame(t: float):                                       # the sun comes down to rest on the horizon
        f = above.copy()
        y = hz - 20 - int(110 * (1 - _ease(t / MOVE_S)))
        f.paste(hexrgb(sun), (W // 2 - r, y - r), ball)
        f.paste(below, (0, hz))
        return f
    return frame


def tides(sat: dt.date, highs: dict):
    from .render import font, hexrgb, mix
    sky, glow, sea, sun = palette(sat)
    cv = _canvas(sky, glow)
    _head(cv, "The Weekend Almanac", "2 OF 3", CREAM, sky, sun, sea)
    big = font("serif-md", 132)
    cv.text((M, 540), "High", big, hexrgb(CREAM), anchor="ls")
    cv.text((M + cv.width("High ", big), 540), "tides", font("serif-it", 132), hexrgb(sun), anchor="ls")
    top, rh, p, cols = 630, 200, M + 24, (520, 790)
    bot = top + 130 + rh * 4
    cv.rrect((M - 24, top, W - M + 24, bot + 24), 36, fill=hexrgb(CREAM))
    for x, t in zip(cols, ("SATURDAY", "SUNDAY")):
        cv.text((x, top + 80), t, font("sans-sb", 29), hexrgb(sea), anchor="ls", tracking=2.5)
    for i, (name, days) in enumerate(highs.items()):
        y = top + 118 + rh * i
        cv.line((p, y), (W - p, y), mix(CREAM, sea, .18), 2)
        parts = name.split() if name == "Vineyard Haven" else [name]
        for k, part in enumerate(parts):
            cv.text((p, y + (88 if len(parts) > 1 else 118) + 56 * k), part, font("serif-md", 50), hexrgb(sea), anchor="ls")
        for x, times in zip(cols, days):
            for k, h in enumerate(times):
                f, yy = font("sans-md", 46), y + (84 if len(times) > 1 else 117) + 66 * k
                cv.text((x, yy), _clock(h), f, hexrgb(sea), anchor="ls")
                cv.text((x + cv.width(_clock(h) + " ", f), yy), "am" if h.hour < 12 else "pm", font("sans", 34),
                        mix(sea, CREAM, .3), anchor="ls")
    cv.text((W / 2, bot + 88), "NOAA predictions. Wind can shift the water.", font("serif-it", 34), hexrgb(CREAM), anchor="ms")
    still = _done(cv)
    return lambda t: still


def story(sat: dt.date, e: dict):
    from .render import font, hexrgb, mix
    sky, glow, sea, sun = palette(sat)
    cv = _canvas(sky, glow)
    _head(cv, "The Weekend Almanac", "3 OF 3", CREAM, sky, sun, sea)
    cv.text((M, 450), "THIS WEEKEND IN", font("sans-sb", 34), hexrgb(sun), anchor="ls", tracking=4)
    cv.text((M - 8, 660), e["year"], font("serif-md", 230), hexrgb(CREAM), anchor="ls")
    top = 790
    p = _card(cv, top, 1590, e["town"], sun, sea)
    _para(cv, e["text"], p, top + 200, (74, 68, 62, 58, 54, 50), W - 2 * p, 440, hexrgb(sea))
    cv.line((p, 1490), (p + 80, 1490), hexrgb(sun), 4)
    cv.text((p, 1545), f"{e['day']:%B} {e['day'].day}, {e['year']}", font("serif-it", 36), mix(sea, CREAM, .25), anchor="ls")
    return _with_drawing(_done(cv), e["art"], 360, (W - M - 340, 385), CREAM, sun)


def ask(pl: dict):
    from PIL import Image, ImageDraw
    from . import art
    from .render import SS, font, hexrgb
    cv = _canvas(SAND1, SAND2)
    _head(cv, "Where on Island", "WEDNESDAY", NAVY, SAND1, NAVY, CREAM)
    cv.text((W / 2, 500), "Where on Island", font("serif-md", 112), hexrgb(NAVY), anchor="ms")
    cv.text((W / 2, 625), "is this?", font("serif-it", 120), hexrgb(RUST), anchor="ms")
    r, cx, cy, z = 360, W // 2, 1065, pl["zoom"]
    big = art.image(pl["art"], int(400 * z * SS), navy=NAVY, accent=GOLD)
    cv.circle((cx, cy), r + 14, hexrgb(NAVY))
    disc = Image.new("RGB", (2 * r * SS,) * 2, hexrgb(CREAM))
    disc.paste(big, tuple(int((r - v * z) * SS) for v in pl["at"]), big)
    mask = Image.new("L", disc.size, 0)
    ImageDraw.Draw(mask).ellipse([0, 0, *disc.size], fill=255)
    cv.img.paste(disc, ((cx - r) * SS, (cy - r) * SS), mask)
    cv.text((W / 2, 1540), "Reply with your guess.", font("serif-md", 58), hexrgb(NAVY), anchor="ms")
    cv.text((W / 2, 1606), "Hint: " + pl["hint"], font("serif-it", 44), hexrgb(NAVY), anchor="ms")
    still = _done(cv)
    return lambda t: still


def answer(pl: dict):
    from .render import fit_font, hexrgb
    cv = _canvas(SAND1, SAND2)
    _head(cv, "Where on Island", "THE ANSWER", NAVY, SAND1, NAVY, CREAM)
    top = 975
    p = _card(cv, top, 1610, pl["town"], RUST, RUST)
    cv.text((p, top + 180), pl["name"], fit_font(cv, pl["name"], "serif-md", 72, W - 2 * p), hexrgb(NAVY), anchor="ls")
    _para(cv, pl["text"], p, top + 275, (56, 52), W - 2 * p, 310, hexrgb(NAVY))
    return _with_drawing(_done(cv), pl["art"], 640, ((W - 640) // 2, 330), NAVY, RUST)


# ---- video ----------------------------------------------------------------------------------
def _encode(frame, seconds: float, track: Path, start: float, out: Path) -> Path:
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(FPS),
         "-i", "-", "-ss", f"{start:.3f}", "-i", str(track), "-t", f"{seconds}", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
         "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    try:
        held = None
        for i in range(int(seconds * FPS)):
            if held is None or i / FPS <= MOVE_S + 0.1:
                held = frame(i / FPS).tobytes()
            proc.stdin.write(held)
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on {out.name}")
    return out


def render(series: str, day: dt.date, out: Path, frames: list[str] | None = None, song: str | None = None) -> dict[str, Path]:
    """{frame: mp4}, with a finished still of each beside it. `day` is the day it posts."""
    if series == "thennow":                        # already made
        key = then_now_for_day(day)
        if not key:
            raise ValueError(f"no Then & Now for {day}")
        return {key: THEN_NOW / f"{key}.mp4"}
    from . import music
    out.mkdir(parents=True, exist_ok=True)
    data = load()
    if series == "weekend":
        sat, names = day + DAY, ["sunsets", "tides", "story"]
        make = {"sunsets": lambda: sunsets(sat), "tides": lambda: tides(sat, high_tides(sat)),
                "story": lambda: story(sat, weekend_entry(sat, data))}
    else:
        pl, names = place_for_day(day), ["ask", "answer"]
        if not pl:
            raise ValueError(f"no place for {day}")
        make = {"ask": lambda: ask(pl), "answer": lambda: answer(pl)}
    total = sum(SECONDS[n] for n in names)
    track = music.excerpt(MUSIC / (song or data[series]["music"]), day, total, out / "music.wav")
    made, at = {}, 0.0
    for i, n in enumerate(names, 1):               # one stretch of song runs on from frame to frame
        if frames is None or n in frames:
            fr = make[n]()
            fr(MOVE_S).save(out / f"{i}-{n}.jpg", quality=92)
            made[n] = _encode(fr, SECONDS[n], track, at, out / f"{series}-{day:%Y%m%d}-{i}-{n}.mp4")
        at += SECONDS[n]
    return made


def check_all() -> list[str]:
    """Everything that would stop a week from posting: run after editing stories.json, events.py or the calendar."""
    from . import art
    from .render import Canvas  # noqa: F401 - a broken renderer should show here
    data, probs = load(), []
    for s in ("weekend", "where"):
        if not (MUSIC / data[s]["music"]).exists():
            probs.append(f"{s}: no song {data[s]['music']}")
    tn = data["thennow"]
    if dt.date.fromisoformat(tn["start"]).weekday() != 5 or tn["every_days"] % 7:
        probs.append("thennow: it should fall on Saturdays")
    probs += [f"thennow: no video {k}.mp4" for k in tn["videos"] if k and not (THEN_NOW / f"{k}.mp4").exists()]
    sat = dt.date.fromisoformat(data["weekend"]["start"]) + DAY
    for x in data["weekend"]["sunday_story"]:
        if dt.date.fromisoformat(x).weekday() != 5:
            probs.append(f"sunday_story {x} isn't a Saturday")
    for k in range(52):
        try:
            story(sat + 7 * k * DAY, weekend_entry(sat + 7 * k * DAY, data))
        except (ValueError, KeyError) as ex:
            probs.append(str(ex))
    for p in data["where"]["places"]:
        try:
            if p["art"] not in art.DRAWINGS or not (p["source"] and p["url"]):
                raise ValueError("needs a known drawing, a source and its address")
            ask(p), answer(p)
        except (ValueError, KeyError) as ex:
            probs.append(f"{p.get('key')}: {ex}")
    return probs
