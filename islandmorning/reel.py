"""Turn an Island Almanac card into a 10-second Reel with a slow zoom and music."""
from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from PIL import Image

from . import config as C
from . import music

SECONDS = 10
W, H = 1080, 1920          # Reels are 9:16
CARD_SCALE = 0.9           # keeps text clear of Instagram's side buttons and caption overlay
CARD_TOP = 300


def frame(card_path: Path, out: Path, bg: str = C.SAND) -> Path:
    """Place the 4:5 card on a 9:16 background in the card's own color."""
    card = Image.open(card_path).convert("RGB")
    cw, ch = int(card.width * CARD_SCALE), int(card.height * CARD_SCALE)
    card = card.resize((cw, ch), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), bg)
    canvas.paste(card, ((W - cw) // 2, CARD_TOP))
    canvas.save(out, "PNG")
    return out


def render(card_path: Path, day: dt.date, out: Path) -> Path:
    """Write an H.264/AAC MP4 Instagram accepts as a Reel."""
    out.parent.mkdir(parents=True, exist_ok=True)
    from .render import almanac_theme
    still = frame(card_path, out.with_suffix(".frame.png"), almanac_theme(day)["bg"])
    track = music.track_for(day, out.parent, seconds=SECONDS + 0.5)
    frames = SECONDS * 30
    # zoom 1.00 -> 1.05 over the clip, from a 2x source so the motion stays smooth
    vf = (f"scale={W*2}:{H*2},zoompan=z='1+0.05*on/{frames}':x='iw/2-(iw/zoom/2)':"
          f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30,format=yuv420p")
    cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(still),
           "-i", str(track), "-vf", vf, "-t", str(SECONDS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30",
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
           "-af", f"afade=t=out:st={SECONDS - 1.5}:d=1.5",
           "-shortest", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return out
