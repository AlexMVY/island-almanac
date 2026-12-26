"""The Sunday recap as a Reel: the cover, then each day's card, then the archive photo.

Each day's drawing sketches itself in and then floats, as on the daily Reels;
every slide eases in slowly, and the next one slides in like a swipe. The Reel
carries its own music (music.recap_track on Sundays); when posted, the theme song (trending.theme) is laid over it."""
from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from PIL import Image

from . import music
from . import reel

W, H, FPS = reel.W, reel.H, 30
COVER_S, CARD_S, LAST_S, FADE_S = 3.8, 3.4, 3.8, 0.4
PUSH = 0.035          # each slide eases in by 3.5% while it's on screen


def _push_vf(d: float) -> str:
    n = int(d * FPS)
    return (f"scale={W*2}:{H*2},zoompan=z='1+{PUSH}*on/{n}':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p")


def _encode(src_args: list[str], d: float, out: Path, stdin=None):
    cmd = ["ffmpeg", "-v", "error", "-y"] + src_args + ["-vf", _push_vf(d), "-t", f"{d}", "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", str(FPS), str(out)]
    return subprocess.Popen(cmd, stdin=stdin) if stdin else subprocess.run(cmd, check=True)


def _still_segment(card: Path, d: float, out: Path) -> Path:
    bg = Image.open(card).convert("RGB").getpixel((6, 6))
    still = reel.frame(card, out.with_suffix(".png"), "#%02x%02x%02x" % bg)
    _encode(["-loop", "1", "-framerate", str(FPS), "-i", str(still)], d, out)
    return out


def _drawing_segment(entry: dict, d: float, out: Path) -> Path:
    from .render import almanac_theme, render_almanac
    day = entry["day"]
    theme = entry.get("theme") or almanac_theme(day)     # specials carry their own colours
    blank = render_almanac(entry, out.with_suffix(".blank.jpg"), theme=theme, draw_art=False,
                           **{k: entry[k] for k in ("brand", "handle", "corner", "band") if k in entry})
    base = Image.open(reel.frame(blank, out.with_suffix(".png"), theme["bg"], theme.get("bg2"))).convert("RGBA")
    proc = _encode(["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(FPS), "-i", "-"],
                   d, out, stdin=subprocess.PIPE)
    try:
        for im, x, y in reel._art_frames(entry, day, FPS, int(d * FPS) + 2):
            f = base.copy()
            reel._paste_subpixel(f, im, x, y)
            proc.stdin.write(f.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed on a recap card")
    return out


def render(slides: list[Path], day: dt.date, out: Path, entries: list[dict] | None = None,
           cover=None, cover_s: float = COVER_S, track_for=music.track_for) -> Path:
    """slides = cover, the seven day cards, [archive]. With entries, the day cards' drawings animate.
    cover(d, path), if given, makes the first slide's video itself (a special's animated intro).
    track_for(day, folder, seconds) gives the music under it."""
    out.parent.mkdir(parents=True, exist_ok=True)
    durs = [cover_s] + [CARD_S] * (len(slides) - 2) + [LAST_S]
    segs = []
    for i, (p, d) in enumerate(zip(slides, durs)):
        seg = out.parent / f"seg-{i:02d}.mp4"
        e = entries[i - 1] if entries and 1 <= i <= len(entries) else None
        if i == 0 and cover:
            segs.append(cover(d, seg))
            continue
        try:
            segs.append(_drawing_segment(e, d, seg) if e and e.get("art") else _still_segment(p, d, seg))
        except Exception:  # noqa: BLE001 - a still card is fine if a drawing can't animate
            segs.append(_still_segment(p, d, seg))
    return join(segs, durs, day, out, track_for)


def join(segs: list[Path], durs: list[float], day: dt.date, out: Path, track_for=music.track_for) -> Path:
    """Video segments, each sliding into the next, with the composed music under them."""
    total = sum(durs) - FADE_S * (len(segs) - 1)
    track = track_for(day, out.parent, seconds=total + 0.5)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for s in segs:
        cmd += ["-i", str(s)]
    cmd += ["-i", str(track)]
    chain, prev, offset = [], "0:v", 0.0
    for i in range(1, len(segs)):
        offset += durs[i - 1] - FADE_S
        chain.append(f"[{prev}][{i}:v]xfade=transition=slideleft:duration={FADE_S}:offset={offset:.2f}[v{i}]")
        prev = f"v{i}"
    chain.append(f"[{prev}]format=yuv420p[vout]")
    cmd += ["-filter_complex", ";".join(chain), "-map", "[vout]", "-map", f"{len(segs)}:a",
            "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-af", f"afade=t=out:st={total - 1.5:.2f}:d=1.5", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return out
