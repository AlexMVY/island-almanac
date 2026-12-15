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


def frame(card_path: Path, out: Path, bg: str = C.SAND, bg2: str | None = None) -> Path:
    """Place the 4:5 card on a 9:16 background in the card's own color (or its fade, carried on)."""
    card = Image.open(card_path).convert("RGB")
    cw, ch = int(card.width * CARD_SCALE), int(card.height * CARD_SCALE)
    card = card.resize((cw, ch), Image.LANCZOS)
    if bg2:
        from .render import gradient
        canvas = gradient((W, H), bg, bg2, origin=((W - cw) // 2, CARD_TOP), scale=cw / 1080)
    else:
        canvas = Image.new("RGB", (W, H), bg)
    canvas.paste(card, ((W - cw) // 2, CARD_TOP))
    canvas.save(out, "PNG")
    return out


from .render import ART_SIZE as _CARD_ART, ART_CY as _CARD_CY  # noqa: E402
ART_SIZE = _CARD_ART * CARD_SCALE           # the drawing's size on the Reel
ART_CENTER = (W / 2, CARD_TOP + _CARD_CY * CARD_SCALE)
DRAW_START, DRAW_SECONDS = 0.3, 2.6         # the drawing sketches itself over these seconds
FLOAT_PX, FLOAT_PERIOD = 6.0, 4.0           # then bobs gently, like a boat at a mooring


def _art_frames(entry: dict, day: dt.date, fps: int, n: int):
    """Yield (image, x, y) for the drawing in each frame: sketch-in, then a slow float."""
    import math
    from . import art
    from .render import almanac_theme, mix, _hex
    t = entry.get("theme") or almanac_theme(day)     # specials carry their own colours
    kw = dict(navy=t["fg"], accent=t["accent"], fill=_hex(mix(t["bg"], t["fg"], 0.07)))
    size = round(ART_SIZE)
    for i in range(n):
        sec = i / fps
        p = (sec - DRAW_START) / DRAW_SECONDS
        im = art.image_progress(entry["art"], max(0.0, p), size, sketch=entry.get("sketch"), **kw)
        settle = min(1.0, max(0.0, (sec - DRAW_START - DRAW_SECONDS) / 1.0))   # ease into the float
        dy = -FLOAT_PX * settle * math.sin(2 * math.pi * max(0.0, sec - DRAW_START - DRAW_SECONDS) / FLOAT_PERIOD)
        yield im, ART_CENTER[0] - size / 2, ART_CENTER[1] - size / 2 + dy


def _paste_subpixel(base: Image.Image, im: Image.Image, x: float, y: float) -> None:
    """Paste with fractional offsets so the float glides instead of stepping a pixel at a time."""
    ix, iy = int(x // 1), int(y // 1)
    fx, fy = x - ix, y - iy
    if fx or fy:
        im = im.transform((im.width + 1, im.height + 1), Image.AFFINE, (1, 0, -fx, 0, 1, -fy),
                          resample=Image.BICUBIC)
    base.alpha_composite(im, (ix, iy))


def render(card_path: Path, day: dt.date, out: Path, entry: dict | None = None) -> Path:
    """Write an H.264/AAC MP4 Instagram accepts as a Reel.

    With the almanac entry, the center drawing is animated (sketches itself in,
    then floats); without it, the finished card simply zooms.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    from .render import almanac_theme, render_almanac
    bg, bg2 = almanac_theme(day)["bg"], almanac_theme(day).get("bg2")
    track = music.track_for(day, out.parent, seconds=SECONDS + 0.5)
    fps, frames = 30, SECONDS * 30
    # zoom 1.00 -> 1.05 over the clip, from a 2x source so the motion stays smooth
    vf = (f"scale={W*2}:{H*2},zoompan=z='1+0.05*on/{frames}':x='iw/2-(iw/zoom/2)':"
          f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={fps},format=yuv420p")
    tail = ["-i", str(track), "-vf", vf, "-t", str(SECONDS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(fps),
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-af", f"afade=t=out:st={SECONDS - 1.5}:d=1.5",
            "-shortest", "-movflags", "+faststart", str(out)]
    if entry is None:
        still = frame(card_path, out.with_suffix(".frame.png"), bg, bg2)
        cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(fps), "-i", str(still)] + tail
        subprocess.run(cmd, check=True)
        return out
    blank = render_almanac(entry, out.with_suffix(".blank.jpg"), theme=almanac_theme(day), draw_art=False,
                           **{k: entry[k] for k in ("brand", "handle") if k in entry})
    base = Image.open(frame(blank, out.with_suffix(".frame.png"), bg, bg2)).convert("RGBA")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-framerate", str(fps), "-i", "-"] + tail
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for im, x, y in _art_frames(entry, day, fps, frames):
            f = base.copy()
            _paste_subpixel(f, im, x, y)
            proc.stdin.write(f.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding the animated reel")
    return out
