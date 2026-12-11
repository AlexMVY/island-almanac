"""The Sunday recap as a Reel: the cover, then each day's card, then the archive photo.

Cards slide in one after another, like swiping, on a 9:16 background in each card's own color.
The Reel carries the composed music; when posted, a trending song is laid over it."""
from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from PIL import Image

from . import music
from .reel import W, H, CARD_SCALE

COVER_S, CARD_S, LAST_S, FADE_S = 3.8, 3.2, 3.8, 0.4
PUSH = 0.035          # each card eases in by 3.5% while it's on screen


def _frame(card: Path, out: Path) -> Path:
    im = Image.open(card).convert("RGB")
    bg = im.getpixel((6, 6))                          # the card's own background color
    cw, ch = int(im.width * CARD_SCALE), int(im.height * CARD_SCALE)
    canvas = Image.new("RGB", (W, H), bg)
    canvas.paste(im.resize((cw, ch), Image.LANCZOS), ((W - cw) // 2, (H - ch) // 2 - 60))
    canvas.save(out, "PNG")
    return out


def render(slides: list[Path], day: dt.date, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = [_frame(p, out.parent / f"reel-{i:02d}.png") for i, p in enumerate(slides)]
    durs = [COVER_S] + [CARD_S] * (len(frames) - 2) + [LAST_S]
    total = sum(durs) - FADE_S * (len(frames) - 1)
    track = music.track_for(day, out.parent, seconds=total + 0.5)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f, d in zip(frames, durs):
        cmd += ["-loop", "1", "-framerate", "30", "-t", f"{d}", "-i", str(f)]
    cmd += ["-i", str(track)]
    chain = []
    for i, d in enumerate(durs):   # slow push-in, rendered from a 2x source so it stays smooth
        n = int(d * 30)
        chain.append(f"[{i}:v]scale={W*2}:{H*2},zoompan=z='1+{PUSH}*on/{n}':x='iw/2-(iw/zoom/2)':"
                     f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30,setsar=1[z{i}]")
    prev, offset = "z0", 0.0
    for i in range(1, len(frames)):
        offset += durs[i - 1] - FADE_S
        lab = f"v{i}"
        chain.append(f"[{prev}][z{i}]xfade=transition=slideleft:duration={FADE_S}:offset={offset:.2f}[{lab}]")
        prev = lab
    chain.append(f"[{prev}]format=yuv420p[vout]")
    cmd += ["-filter_complex", ";".join(chain), "-map", "[vout]", "-map", f"{len(frames)}:a",
            "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-af", f"afade=t=out:st={total - 1.5:.2f}:d=1.5", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return out
