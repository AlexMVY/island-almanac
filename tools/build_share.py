"""Share pictures for every day of the year, rebuilt with the site.

  site/share/MM-DD.jpg        1200x630 link preview (og:image) for the day page
  site/share/MM-DD-story.jpg  1080x1920 picture for Instagram Stories, tagged @island_almanac

Each shows the day's featured story from data.json (the same one as the home page card),
in that month's calendar colours, with its line drawing.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from islandmorning import art  # noqa: E402

FONTS = ROOT / "islandmorning" / "fonts"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
PLAN = json.loads((ROOT / "islandmorning/almanac_data/calendar_plan.json").read_text())["months"]
ACCENT = "#EF9F27"


@lru_cache(maxsize=None)
def font(kind: str, size: int):
    fname, var = {"serif": ("Lora-Variable.ttf", "Regular"), "serif-md": ("Lora-Variable.ttf", "Medium"),
                  "sans-md": ("Inter-Medium.otf", None), "sans-sb": ("Inter-SemiBold.otf", None)}[kind]
    f = ImageFont.truetype(str(FONTS / fname), size)
    if var:
        try:
            f.set_variation_by_name(var)
        except (OSError, ValueError):
            pass
    return f


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def wrap(draw, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(draw, text, kind, sizes, width, max_lines):
    for s in sizes:
        f = font(kind, s)
        lines = wrap(draw, text, f, width)
        if len(lines) <= max_lines:
            return f, lines
    f = font(kind, sizes[-1])
    lines = wrap(draw, text, f, width)[:max_lines]
    lines[-1] = lines[-1].rstrip(".,;") + "…"
    return f, lines


def tracked(draw, xy, text, f, fill, track):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + track
    return x


def tracked_len(draw, text, f, track):
    return sum(draw.textlength(ch, font=f) + track for ch in text) - track


def texts(e, m, d):
    dated = e.get("kind") == "dated"
    kick = f"{MONTHS[m - 1].upper()} {d} · {'ON THIS DAY' if dated else 'ISLAND FACT'}"
    return kick, e.get("big", ""), e.get("text", "")


def disc(img, cx, cy, r, bg, fg, name):
    dr = ImageDraw.Draw(img)
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mix(bg, fg, .07))
    a = art.image(name, int(r * 1.55), navy=fg, accent=ACCENT)
    img.paste(a, (cx - a.width // 2, cy - a.height // 2), a)


def og(e, m, d):
    p = PLAN[m - 1]
    bg, fg, soft = p["bg"], p["fg"], p["soft"]
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), rgb(bg))
    disc(img, 270, 315, 205, bg, fg, e.get("art") or "island")
    dr = ImageDraw.Draw(img)
    kick, big, text = texts(e, m, d)
    x, w = 540, 600
    tracked(dr, (x, 92), kick, font("sans-sb", 21), rgb(soft), 3)
    bf = font("serif-md", 104 if len(big) <= 6 else 64)
    dr.text((x, 128), big, font=bf, fill=rgb(fg))
    top = 128 + (118 if len(big) <= 6 else 84)
    f, lines = fit(dr, text, "serif", (34, 31, 28, 26), w, 5)
    lh = int(f.size * 1.36)
    for i, ln in enumerate(lines):
        dr.text((x, top + i * lh), ln, font=f, fill=rgb(fg))
    dr.line([(x, 528), (x + w, 528)], fill=mix(bg, fg, .25), width=2)
    dr.text((x, 546), "Island Almanac", font=font("serif-md", 26), fill=rgb(fg))
    s = "islandalmanac.com · @island_almanac"
    sf = font("sans-md", 20)
    dr.text((x + w - dr.textlength(s, font=sf), 552), s, font=sf, fill=rgb(soft))
    return img


def story(e, m, d, pal=None):
    p = pal or PLAN[m - 1]
    bg, fg, soft = p["bg"], p["fg"], p["soft"]
    W, H = 1080, 1920
    TOP, BOT = 250, 1670          # Instagram's own buttons cover the top and bottom 250px
    img = Image.new("RGB", (W, H), rgb(bg))
    dr = ImageDraw.Draw(img)
    kick, big, text = texts(e, m, d)
    kick = e.get("kick", kick)
    tf, kf, hf, sf = font("sans-sb", 26), font("sans-sb", 30), font("sans-sb", 38), font("sans-md", 28)
    bf = font("serif-md", 150 if len(big) <= 6 else 92)
    big_h = 175 if len(big) <= 6 else 120
    f, lines = fit(dr, text, "serif", (50, 46, 42, 38), 880, 7)
    lh = int(f.size * 1.36)
    # measure everything, then shrink the drawing until it all fits between the safe lines
    def total(r):
        return 36 + 50 + 2 * r + 60 + 40 + 16 + big_h + len(lines) * lh + 56 + 78 + 22 + 34
    r = 330
    while total(r) > BOT - TOP and r > 170:
        r -= 10
    y = TOP + max(0, (BOT - TOP - total(r)) // 2)
    t = "ISLAND ALMANAC · MARTHA'S VINEYARD"
    tracked(dr, ((W - tracked_len(dr, t, tf, 5)) / 2, y), t, tf, rgb(soft), 5)
    y += 36 + 50
    disc(img, W // 2, y + r, r, bg, fg, e.get("art") or "island")
    y += 2 * r + 60
    tracked(dr, ((W - tracked_len(dr, kick, kf, 4)) / 2, y), kick, kf, rgb(soft), 4)
    y += 40 + 16
    dr.text(((W - dr.textlength(big, font=bf)) / 2, y), big, font=bf, fill=rgb(fg))
    y += big_h
    for ln in lines:
        dr.text(((W - dr.textlength(ln, font=f)) / 2, y), ln, font=f, fill=rgb(fg))
        y += lh
    y += 56
    h = "@island_almanac"
    hw = dr.textlength(h, font=hf)
    bx = (W - hw) / 2 - 34
    dr.rounded_rectangle([bx, y, bx + hw + 68, y + 78], radius=39, fill=rgb(fg))
    dr.text((bx + 34, y + 15), h, font=hf, fill=rgb(bg))
    y += 78 + 22
    s = "islandalmanac.com"
    dr.text(((W - dr.textlength(s, font=sf)) / 2, y), s, font=sf, fill=rgb(soft))
    return img


def build(site: Path):
    days = json.loads((site / "data.json").read_text())["days"]
    out = site / "share"
    out.mkdir(exist_ok=True)
    for md, e in days.items():
        m, d = int(md[:2]), int(md[3:])
        og(e, m, d).save(out / f"{md}.jpg", quality=86, optimize=False)
        story(e, m, d).save(out / f"{md}-story.jpg", quality=86, optimize=False)
    return len(days)


if __name__ == "__main__":
    print(build(ROOT / "site"), "days")
