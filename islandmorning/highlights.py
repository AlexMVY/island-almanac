"""Post the Highlight slides (tools/build_highlights.py) as video Stories with music.

Each slide becomes a 6-second Story that eases in slowly, carrying a slice of one
composed tune per Highlight, so the music runs on from slide to slide. Stories go
up in Highlight order (Start here, Towns, Topics, Jaws, Lighthouses); saving them
into Highlights and choosing covers is done in the Instagram app.
"""
from __future__ import annotations

import datetime as dt
import logging
import subprocess
import sys
import time
from pathlib import Path

from . import music, publish
from .weekly_reel import _push_vf, FPS

log = logging.getLogger(__name__)
SECONDS = 6.0
GROUPS = [("start", 101), ("towns", 202), ("topics", 303), ("jaws", 404), ("lighthouses", 505)]


def slides(out: Path) -> dict[str, list[Path]]:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    import build_highlights
    build_highlights.build(out)
    return {g: sorted(out.glob(f"{g}-*.jpg"), key=lambda p: int(p.stem.split("-")[1])) for g, _ in GROUPS}


def videos(out: Path, only: set[str] | None = None) -> list[tuple[str, Path]]:
    out.mkdir(parents=True, exist_ok=True)
    made, groups = [], slides(out)
    for group, seed in GROUPS:
        if only and group not in only:
            continue
        files = groups[group]
        track = music.track_for(dt.date.fromordinal(700000 + seed), out / group, seconds=SECONDS * len(files) + 1)
        for i, img in enumerate(files):
            mp4 = out / group / f"{img.stem}.mp4"
            start = i * SECONDS
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(img),
                 "-ss", f"{start}", "-t", f"{SECONDS}", "-i", str(track),
                 "-vf", _push_vf(SECONDS), "-t", f"{SECONDS}", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "18", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                 "-af", "afade=t=in:d=0.3,afade=t=out:st=5.6:d=0.4" if i == len(files) - 1 else "afade=t=in:d=0.05",
                 "-shortest", "-movflags", "+faststart", str(mp4)], check=True)
            made.append((group, mp4))
    return made


def post(out: Path, only: set[str] | None = None) -> int:
    n = 0
    for group, mp4 in videos(out, only):
        publish.publish_story_video(mp4)
        n += 1
        log.info("posted %s %s", group, mp4.name)
        time.sleep(4)          # keep them in order
    return n
