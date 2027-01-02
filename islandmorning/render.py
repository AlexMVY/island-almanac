"""Renders Island Morning images with Pillow.

All layout is written in 1080-px units; images are drawn at 2x and downsampled
for smooth edges. Outputs JPEG (Instagram's API requires JPEG for images).
"""
from __future__ import annotations

import datetime as dt
import random
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config as C

SS = 2  # supersampling factor


def hexrgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a: str, b: str, t: float) -> tuple:
    """Blend color a toward b by t (0..1)."""
    ra, rb = hexrgb(a), hexrgb(b)
    return tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


NAVY, SAND, BLUE, ACCENT = (hexrgb(c) for c in (C.NAVY, C.SAND, C.BLUE, C.ACCENT))
MUTED = mix(C.NAVY, C.SAND, 0.42)        # navy text, softened
RULE = mix(C.NAVY, C.SAND, 0.78)          # hairlines on sand
SAND_SOFT = mix(C.SAND, C.NAVY, 0.30)     # sand text on navy, softened
NAVY_RULE = mix(C.NAVY, C.SAND, 0.22)     # hairlines on navy


@lru_cache(maxsize=None)
def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    files = {
        "serif": ("Lora-Variable.ttf", "Regular"), "serif-md": ("Lora-Variable.ttf", "Medium"),
        "serif-sb": ("Lora-Variable.ttf", "SemiBold"), "serif-it": ("Lora-Italic-Variable.ttf", "Italic"),
        "sans": ("Inter-Regular.otf", None), "sans-md": ("Inter-Medium.otf", None),
        "sans-sb": ("Inter-SemiBold.otf", None), "display-light": ("InterDisplay-Light.otf", None),
    }
    fname, var = files[kind]
    f = ImageFont.truetype(str(C.FONTS / fname), size * SS)
    if var:
        try:
            f.set_variation_by_name(var)
        except (OSError, ValueError):
            pass
    return f


class Canvas:
    def __init__(self, w: int, h: int, bg):
        self.w, self.h = w, h
        self.img = Image.new("RGB", (w * SS, h * SS), bg)
        self.d = ImageDraw.Draw(self.img)

    # geometry in 1080-units -------------------------------------------------
    def text(self, xy, s, f, fill, anchor="la", tracking=0):
        x, y = xy
        if tracking:
            # manual letterspacing for small-caps labels
            fnt = f
            total = sum(fnt.getlength(ch) for ch in s) + tracking * SS * (len(s) - 1)
            if anchor[0] == "r":
                x = x - total / SS
            elif anchor[0] == "m":
                x = x - total / SS / 2
            cx = x * SS
            for ch in s:
                self.d.text((cx, y * SS), ch, font=fnt, fill=fill, anchor="l" + anchor[1])
                cx += fnt.getlength(ch) + tracking * SS
            return
        self.d.text((x * SS, y * SS), s, font=f, fill=fill, anchor=anchor)

    def width(self, s, f, tracking=0):
        return (f.getlength(s) + tracking * SS * max(len(s) - 1, 0)) / SS

    def line(self, a, b, fill, w=2):
        self.d.line([(a[0] * SS, a[1] * SS), (b[0] * SS, b[1] * SS)], fill=fill, width=w * SS)

    def rrect(self, box, r, fill=None, outline=None, w=2):
        self.d.rounded_rectangle([v * SS for v in box], radius=r * SS, fill=fill, outline=outline,
                                 width=w * SS if outline else 0)

    def circle(self, c, r, fill):
        x, y = c
        self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=fill)

    def save(self, path: Path) -> Path:
        out = self.img.resize((self.w, self.h), Image.LANCZOS)
        path.parent.mkdir(parents=True, exist_ok=True)
        out.save(path, "JPEG", quality=92, optimize=True, progressive=True)
        return path


# ---------------------------------------------------------------- pieces
def fit_font(cv: Canvas, s: str, kind: str, size: int, max_w: float, min_size: int = 18):
    while size > min_size and cv.width(s, font(kind, size)) > max_w:
        size -= 2
    return font(kind, size)


def wrap(cv: Canvas, s: str, f, max_w: float, max_lines: int = 99) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if cv.width(trial, f) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and cv.width(last + "…", f) > max_w:
            last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
        lines[-1] = last.rstrip(",.;:") + "…"
    return lines


def sunrise_icon(cv: Canvas, x: float, y: float, size: float, sun=ACCENT, line=NAVY):
    """Half sun on a horizon with five rays. (x, y) = top-left of a size×size box."""
    cx, hy = x + size / 2, y + size * 0.72
    r = size * 0.24
    d, s = cv.d, SS
    d.pieslice([(cx - r) * s, (hy - r) * s, (cx + r) * s, (hy + r) * s], 180, 360, fill=sun)
    import math
    for ang in (180, 225, 270, 315, 360):
        a = math.radians(ang)
        r1, r2 = r + size * 0.09, r + size * 0.2
        cv.line((cx + r1 * math.cos(a), hy + r1 * math.sin(a)), (cx + r2 * math.cos(a), hy + r2 * math.sin(a)),
                sun, w=max(2, round(size * 0.055)))
    cv.line((x + size * 0.04, hy), (x + size * 0.96, hy), line, w=max(2, round(size * 0.05)))
    # two short water lines
    cv.line((x + size * 0.22, hy + size * 0.14), (x + size * 0.78, hy + size * 0.14), line, w=max(2, round(size * 0.035)))


def header(cv: Canvas, y: float, right_text: str, on_dark=False, margin=72, brand: str = C.BRAND,
           logo: str = "sunrise"):
    fg = SAND if on_dark else NAVY
    if logo == "seal":
        from . import art
        im = art.seal(62 * SS, ring=False)
        cv.img.paste(im, (int(margin * SS), int((y - 8) * SS)), im)
    else:
        sunrise_icon(cv, margin, y - 6, 58, line=fg)
    cv.text((margin + 74, y + 30), brand, font("serif-sb", 44), fg, anchor="ls")
    cv.text((margin + 76, y + 62), C.TAGLINE.upper(), font("sans-sb", 15),
            hexrgb(C.ACCENT) if on_dark else BLUE, anchor="ls", tracking=3.2)
    cv.text((cv.w - margin, y + 26), right_text.upper(), font("sans-md", 20),
            SAND_SOFT if on_dark else MUTED, anchor="rs", tracking=2.5)


def label(cv: Canvas, xy, s, color=BLUE, size=19):
    cv.text(xy, s.upper(), font("sans-sb", size), color, tracking=2.2)


def fmt_t(t: dt.datetime | None, short=False) -> str:
    if t is None:
        return "—"
    s = t.strftime("%-I:%M %p")
    return s.replace(" AM", "a").replace(" PM", "p") if short else s


def deg(v) -> str:
    return "—" if v is None else f"{round(v)}°"


def outlook_panel(cv: Canvas, box, o: dict, compact=False):
    x0, y0, x1, y1 = box
    cv.rrect(box, 22, fill=NAVY)
    pad = 34
    cv.circle((x0 + pad + 9, y0 + 44), 9, fill=hexrgb(o["color"]))
    label(cv, (x0 + pad + 30, y0 + 35), "Boat outlook", color=SAND_SOFT, size=18)
    cv.text((x1 - pad, y0 + 50), o["disclaimer"].upper(), font("sans-sb", 16), hexrgb(C.ACCENT),
            anchor="rs", tracking=1.6)
    hf = fit_font(cv, o["headline"], "serif-md", 40 if not compact else 34, x1 - x0 - 2 * pad)
    cv.text((x0 + pad, y0 + 105), o["headline"], hf, SAND, anchor="ls")
    if not compact:
        df = fit_font(cv, o["detail"], "sans", 22, x1 - x0 - 2 * pad)
        cv.text((x0 + pad, y0 + 145), o["detail"], df, SAND_SOFT, anchor="ls")


def footer(cv: Canvas, updated: dt.datetime, credit: str, on_dark=False, y=None, margin=72):
    y = y or cv.h - 52
    col = SAND_SOFT if on_dark else MUTED
    f = font("sans", 18)
    cv.text((margin, y), credit, f, col, anchor="ls")
    cv.text((cv.w - margin, y), f"Updated {fmt_t(updated)} {updated.strftime('%Z')}", f, col, anchor="rs")


CREDIT = f"Data: NWS · NOAA tides · NDBC buoy {C.BUOY_ID} · {C.HANDLE}"


# ---------------------------------------------------------------- daily feed (1080×1080)
def render_daily(d: dict, path: Path) -> Path:
    cv = Canvas(1080, 1080, SAND)
    M = 72
    header(cv, 58, d["date"].strftime("%a · %b %-d"))
    cv.line((M, 140), (cv.w - M, 140), RULE, 2)

    # hero
    big = font("serif-md", 190)
    temp = deg(d["temp_now"])
    cv.text((M - 6, 352), temp, big, NAVY, anchor="ls")
    tx = M + cv.width(temp, big) + 34
    avail = cv.w - M - tx
    cf = fit_font(cv, d["conditions"], "serif-it", 48, avail * 1.9, 34)
    lines = wrap(cv, d["conditions"], cf, avail, 2)
    y = 228 if len(lines) == 1 else 212
    for ln in lines:
        cv.text((tx, y), ln, cf, NAVY, anchor="ls")
        y += cf.size / SS * 1.15
    y += 6
    cv.text((tx, y + 20), f"High {deg(d['high'])}  ·  Low {deg(d['low'])}", font("sans-md", 26), NAVY, anchor="ls")
    now = f"Now {d['now_wind']}" if d.get("now_wind") else ""
    if d.get("obs_time"):
        now += f"  ·  obs {fmt_t(d['obs_time'])}"
    cv.text((tx, y + 60), now, font("sans", 22), MUTED, anchor="ls")
    cv.line((M, 410), (cv.w - M, 410), RULE, 2)

    # 2×2 grid
    gx0, gx1, gy0, gh = M, cv.w - M, 410, 180
    mid = (gx0 + gx1) / 2
    cells = [
        ("Wind today", d["wind"], d["wind_sub"]),
        ("Water · Nantucket Sound", deg(d["water_f"]) + "F" if d["water_f"] is not None else "—", d["water_sub"]),
        (f"High tide · {C.TIDE_PRIMARY}", d["tides_text"], d["tides_sub"]),
        ("Sunset", fmt_t(d["sunset"]), f"Sunrise {fmt_t(d['sunrise'])}  ·  {d['moon']}"),
    ]
    for i, (lab, val, sub) in enumerate(cells):
        col, row = i % 2, i // 2
        x = gx0 + (0 if col == 0 else (mid - gx0) + 36)
        w = (mid - gx0) - 36
        top = gy0 + row * gh
        label(cv, (x, top + 50), lab)
        vf = fit_font(cv, val, "serif-md", 54, w, 30)
        cv.text((x, top + 120), val, vf, NAVY, anchor="ls")
        sf = fit_font(cv, sub, "sans", 22, w, 16)
        cv.text((x, top + 158), sub, sf, MUTED, anchor="ls")
    cv.line((mid, gy0 + 30), (mid, gy0 + 2 * gh - 24), RULE, 2)
    cv.line((M, gy0 + gh), (cv.w - M, gy0 + gh), RULE, 2)

    outlook_panel(cv, (M, 790, cv.w - M, 970), d["outlook"])
    footer(cv, d["updated"], CREDIT, y=1026)
    return cv.save(path)


# ---------------------------------------------------------------- alert story (1080×1920)
def render_alert_story(a: dict, outlook: dict | None, updated: dt.datetime, path: Path) -> Path:
    cv = Canvas(1080, 1920, NAVY)
    M = 84
    header(cv, 260, "Alert", on_dark=True, margin=M)   # below IG's top UI (~250px)
    cv.line((M, 350), (cv.w - M, 350), NAVY_RULE, 2)

    kind = "Coastal alert" if any(k in a["event"] for k in ("Coastal", "Surge", "Surf", "Flood")) else "Marine alert"
    pill_f = font("sans-sb", 24)
    pw = cv.width(kind.upper(), pill_f, 2.5) + 56
    cv.rrect((M, 430, M + pw, 486), 28, fill=ACCENT)
    cv.text((M + 28, 467), kind.upper(), pill_f, NAVY, anchor="ls", tracking=2.5)

    ef = fit_font(cv, a["event"], "serif-md", 104, (cv.w - 2 * M) * 2.6, 64)
    y = 620
    for ln in wrap(cv, a["event"], ef, cv.w - 2 * M, 3):
        cv.text((M, y), ln, ef, SAND, anchor="ls")
        y += ef.size / SS * 1.08
    y += 20
    if a.get("ends"):
        until = f"Until {a['ends'].strftime('%a, %b %-d')} · {fmt_t(a['ends'])}"
        cv.text((M, y), until, font("sans-md", 38), hexrgb(C.BLUE), anchor="ls")
        y += 64
    area = re.sub(r"\bDukes\b(?! County)", "Dukes County (Martha's Vineyard)", a["area"]).replace("; ", " · ")
    for ln in wrap(cv, area, font("sans", 30), cv.w - 2 * M, 2):
        cv.text((M, y), ln, font("sans", 30), SAND_SOFT, anchor="ls")
        y += 44
    y += 36
    cv.line((M, y), (cv.w - M, y), NAVY_RULE, 2)
    y += 90
    wf = font("serif-it", 46)
    for ln in wrap(cv, a["what"], wf, cv.w - 2 * M, 5):
        cv.text((M, y), ln, wf, SAND, anchor="ls")
        y += 66
    when_lines = wrap(cv, a.get("when") or "", font("sans", 28), cv.w - 2 * M, 2)
    if when_lines and y + 16 + 42 * len(when_lines) < 1400:   # keep clear of the outlook box
        y += 16
        for ln in when_lines:
            cv.text((M, y), ln, font("sans", 28), SAND_SOFT, anchor="ls")
            y += 42

    if outlook:
        box = (M, 1440, cv.w - M, 1610)
        cv.rrect(box, 22, outline=NAVY_RULE, w=2)
        cv.circle((M + 43, 1484), 10, fill=hexrgb(outlook["color"]))
        label(cv, (M + 66, 1475), "Boat outlook", color=SAND_SOFT, size=20)
        cv.text((M + 34, 1548), outlook["headline"], fit_font(cv, outlook["headline"], "serif-md", 42, cv.w - 2 * M - 68), SAND, anchor="ls")
        cv.text((M + 34, 1588), outlook["disclaimer"].upper(), font("sans-sb", 18), ACCENT, anchor="ls", tracking=1.8)
    footer(cv, updated, "Source: National Weather Service, Boston/Norton", on_dark=True, y=1668, margin=M)
    return cv.save(path)


# ---------------------------------------------------------------- weekend (1080×1080)
def render_weekend(w: dict, path: Path) -> Path:
    cv = Canvas(1080, 1080, SAND)
    M = 72
    header(cv, 58, w["range_text"])
    cv.line((M, 140), (cv.w - M, 140), RULE, 2)
    label(cv, (M, 196), "Weekend outlook")
    cv.text((M, 262), "The weekend on the Vineyard", font("serif-it", 50), NAVY, anchor="ls")

    days = w["days"]
    n = len(days)
    colw = (cv.w - 2 * M) / n
    top = 300
    for i, day in enumerate(days):
        x = M + i * colw + (0 if i == 0 else 32)
        cw = colw - 32 - (0 if i == 0 else 0)
        if i:
            cv.line((M + i * colw, top + 20), (M + i * colw, top + 470), RULE, 2)
        cv.text((x, top + 52), day["name"], font("serif-sb", 38), NAVY, anchor="ls")
        hl = f"{deg(day['high'])} / {deg(day['low'])}"
        cv.text((x, top + 142), hl, fit_font(cv, hl, "serif-md", 78, cw), NAVY, anchor="ls")
        cf = font("serif-it", 30)
        yy = top + 192
        for ln in wrap(cv, day["conditions"], cf, cw, 2):
            cv.text((x, yy), ln, cf, NAVY, anchor="ls")
            yy += 38
        yy = top + 262
        for lab, val in (("Wind", day["wind"]), ("High tides", day["tides_text"]), ("Sunset", fmt_t(day["sunset"]))):
            label(cv, (x, yy), lab, size=16)
            cv.text((x, yy + 50), val, fit_font(cv, val, "sans-md", 25, cw, 16), NAVY, anchor="ls")
            yy += 76
        # outlook chip
        o = day["outlook"]
        if o:
            cv.circle((x + 9, top + 505), 8, fill=hexrgb(o["color"]))
            cv.text((x + 28, top + 513), f"Boats: {o['short']}", font("sans-md", 22), NAVY, anchor="ls")

    box = (M, 840, cv.w - M, 970)
    cv.rrect(box, 22, fill=NAVY)
    cv.text((M + 34, 893), "Boat outlook is an unofficial read of the NWS marine forecast.", font("sans", 22), SAND_SOFT, anchor="ls")
    cv.text((M + 34, 935), "Always confirm sailings with the Steamship Authority.", font("serif-md", 30), SAND, anchor="ls")
    footer(cv, w["updated"], CREDIT, y=1026)
    return cv.save(path)


# ---------------------------------------------------------------- profile avatar
def render_avatar(path: Path) -> Path:
    cv = Canvas(1080, 1080, NAVY)
    sunrise_icon(cv, 240, 200, 600, sun=ACCENT, line=SAND)
    return cv.save(path)


def render_almanac_avatar(path: Path) -> Path:
    """Island Almanac profile picture: the coastline seal on sand (Instagram crops to a circle)."""
    from . import art
    cv = Canvas(1080, 1080, SAND)
    im = art.seal(1000 * SS)
    cv.img.paste(im, (40 * SS, 40 * SS), im)
    return cv.save(path)


# ---------------------------------------------------------------- harbor traffic story (1080×1920)
def _coast():
    import json
    return json.loads((C.PKG / "assets" / "sound_coast.json").read_text())


def render_traffic(vessels: list[dict], updated: dt.datetime, path: Path,
                   view=(41.432, -70.712, 41.574, -70.502)) -> Path:
    import math
    cv = Canvas(1080, 1920, NAVY)
    M = 84
    header(cv, 260, "Harbor traffic", on_dark=True, margin=M)
    cv.line((M, 350), (cv.w - M, 350), NAVY_RULE, 2)
    cv.text((M, 440), "Boats on the Sound", font("serif-md", 72), SAND, anchor="ls")
    cv.text((M, 492), f"Passenger vessels by AIS, as of {fmt_t(updated)}", font("sans", 28), SAND_SOFT, anchor="ls")

    # map panel
    s, w, n, e = view
    k = math.cos(math.radians((s + n) / 2))
    mx0, my0, mw = M, 540, cv.w - 2 * M
    mh = mw * (n - s) / ((e - w) * k)
    water = mix(C.NAVY, C.BLUE, 0.16)
    land = mix(C.SAND, C.NAVY, 0.08)
    cv.rrect((mx0, my0, mx0 + mw, my0 + mh), 22, fill=water)

    def P(lat, lon):
        return (mx0 + (lon - w) / (e - w) * mw, my0 + (n - lat) / (n - s) * mh)

    layer = Image.new("RGB", cv.img.size, water)
    ld = ImageDraw.Draw(layer)
    geo = _coast()["land"]
    polys = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
    for poly in polys:
        for i, ring in enumerate(poly):
            pts = [tuple(v * SS for v in P(lat, lon)) for lon, lat in ring]
            ld.polygon(pts, fill=land if i == 0 else water)
    mask = Image.new("L", cv.img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([mx0 * SS, my0 * SS, (mx0 + mw) * SS, (my0 + mh) * SS], radius=22 * SS, fill=255)
    cv.img.paste(layer, (0, 0), mask)

    from .ais import TERMINALS
    placed: list[tuple] = []

    def tag(x, y, text, f, fg, bg, pad=8):
        """Label on a small rounded tag; nudged down if it would overlap an earlier one."""
        tw, th = cv.width(text, f, 1) + 2 * pad, f.size / SS + 2 * pad - 4
        x = min(x, mx0 + mw - tw - 8)
        for _ in range(6):
            r = (x, y, x + tw, y + th)
            if not any(r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3] for q in placed):
                break
            y += th + 6
        placed.append(r)
        cv.rrect(r, 8, fill=bg)
        cv.text((x + pad, y + th - pad + 1), text, f, fg, anchor="ls", tracking=1)

    tf = font("sans-sb", 16)
    for name, (la, lo) in TERMINALS.items():
        x, y = P(la, lo)
        if mx0 < x < mx0 + mw and my0 < y < my0 + mh:
            cv.circle((x, y), 6, fill=NAVY)

    vf = font("sans-sb", 19)
    for v in vessels:
        x, y = P(v["lat"], v["lon"])
        if not (mx0 < x < mx0 + mw and my0 < y < my0 + mh):
            continue
        col = ACCENT if v["underway"] else BLUE
        if v["underway"] and v.get("course") is not None:
            a = math.radians(v["course"])
            pts = []
            for ang, r in ((0, 30), (140, 20), (180, 9), (220, 20)):
                b = a + math.radians(ang)
                pts.append(((x + r * math.sin(b)) * SS, (y - r * math.cos(b)) * SS))
            cv.d.polygon(pts, fill=col, outline=NAVY, width=2 * SS)
        else:
            cv.circle((x, y), 13, fill=NAVY)
            cv.circle((x, y), 10, fill=col)
        tag(x + 20, y - 46, v["name"].upper(), vf, NAVY, SAND)

    for name, (la, lo) in TERMINALS.items():   # terminal names after boats, so boats keep their spots
        x, y = P(la, lo)
        if mx0 < x < mx0 + mw and my0 < y < my0 + mh:
            tag(x - cv.width(name.upper(), tf, 1) / 2 - 8, y + 14, name.upper(), tf, SAND, NAVY, pad=7)

    # list (as many rows as fit above the disclaimer)
    y = my0 + mh + 72
    rows = max(0, int((1560 - y) // 56) + 1)
    shown = vessels[:rows]
    if not vessels:
        cv.text((M, y), "No passenger vessels reporting right now.", font("serif-it", 40), SAND, anchor="ls")
    for v in shown:
        col = ACCENT if v["underway"] else BLUE
        cv.circle((M + 9, y - 11), 9, fill=col)
        cv.text((M + 34, y), v["name"], fit_font(cv, v["name"], "serif-md", 36, 430, 26), SAND, anchor="ls")
        cv.text((cv.w - M, y), v["status"], fit_font(cv, v["status"], "sans-md", 26, 430, 20), SAND_SOFT, anchor="rs")
        y += 56

    box = (M, 1590, cv.w - M, 1676)
    cv.rrect(box, 20, outline=NAVY_RULE, w=2)
    cv.text((M + 30, 1626), "POSITIONS ONLY · NOT FERRY STATUS", font("sans-sb", 18), ACCENT, anchor="ls", tracking=1.8)
    cv.text((M + 30, 1660), "Check sailings with the Steamship Authority", font("sans", 24), SAND, anchor="ls")
    footer(cv, updated, "AIS via AISStream.io · shoreline GSHHG", on_dark=True, y=1716, margin=M)
    return cv.save(path)


# ---------------------------------------------------------------- island almanac (1080×1350)
# Island Almanac color themes. Each day draws one at random (seeded by the date, so a re-run gives the
# same card) from the season's set, never the same as the day before -- so the grid doesn't run in a
# visible cycle. fg = text and line art, label = small caps kicker, accent = the drawing's warm spot.
ALMANAC_THEMES = [
    # cool
    {"name": "frost",     "bg": "#E8ECF0", "fg": "#1E2F45", "label": "#4A6A8A", "accent": "#EF9F27"},
    {"name": "sky",       "bg": "#E2EEF9", "fg": "#042C53", "label": "#2563A6", "accent": "#EF9F27"},
    {"name": "slate",     "bg": "#CDD9E7", "fg": "#1C2E4A", "label": "#3D5F8F", "accent": "#EF9F27"},
    {"name": "ice",       "bg": "#E7E5F1", "fg": "#2A2850", "label": "#5B579A", "accent": "#EF9F27"},
    {"name": "seaglass",  "bg": "#DDEEE5", "fg": "#0B3A4A", "label": "#25705F", "accent": "#EF9F27"},
    {"name": "pine",      "bg": "#CFDCCB", "fg": "#1C3328", "label": "#3E6B55", "accent": "#EF9F27"},
    {"name": "harbor",    "bg": "#042C53", "fg": "#FAEEDA", "label": "#8EC0F2", "accent": "#EF9F27"},
    {"name": "storm",     "bg": "#2E3B47", "fg": "#F2EDE4", "label": "#A9C4DA", "accent": "#EF9F27"},
    {"name": "teal",      "bg": "#0F4C5C", "fg": "#EAF4F2", "label": "#8FD3CF", "accent": "#EF9F27"},
    {"name": "wintergreen", "bg": "#1F3D33", "fg": "#EEF2EA", "label": "#A8C9B4", "accent": "#EF9F27"},
    # spring
    {"name": "meadow",    "bg": "#E8EED8", "fg": "#22381F", "label": "#4F6B2A", "accent": "#EF9F27"},
    {"name": "blush",     "bg": "#F6E2E4", "fg": "#4A2030", "label": "#A84B66", "accent": "#EF9F27"},
    {"name": "lilac",     "bg": "#ECE4F2", "fg": "#2F2547", "label": "#6A4F9A", "accent": "#EF9F27"},
    {"name": "butter",    "bg": "#F7F0D2", "fg": "#3A3015", "label": "#8A6D12", "accent": "#C9452F"},
    # summer
    {"name": "sand",      "bg": "#FAEEDA", "fg": "#042C53", "label": "#2563A6", "accent": "#EF9F27"},
    {"name": "dune",      "bg": "#F5DCBB", "fg": "#042C53", "label": "#9A4E12", "accent": "#EF9F27"},
    {"name": "coral",     "bg": "#F9DDD2", "fg": "#4A1F14", "label": "#B5472A", "accent": "#EF9F27"},
    {"name": "sunflower", "bg": "#F8E7B0", "fg": "#3A2A05", "label": "#946A00", "accent": "#C9452F"},
    # fall
    {"name": "cranberry", "bg": "#F4E1DC", "fg": "#3A1F2B", "label": "#9B2C35", "accent": "#C9452F"},
    {"name": "mustard",   "bg": "#F0E0B0", "fg": "#3A2C08", "label": "#8C6A12", "accent": "#C9452F"},
    {"name": "olive",     "bg": "#DEDCC2", "fg": "#33361A", "label": "#6A6E2F", "accent": "#EF9F27"},
    {"name": "rust",      "bg": "#7A3B22", "fg": "#F7EBDD", "label": "#F0B38A", "accent": "#F2C14E"},
    # bright summer
    {"name": "aqua",      "bg": "#8FDCDD", "fg": "#06303F", "label": "#0B5868", "accent": "#FFD23F"},
    {"name": "lemon",     "bg": "#FFE36E", "fg": "#2E2400", "label": "#8A5A00", "accent": "#F05A3C"},
    {"name": "watermelon","bg": "#FF9C94", "fg": "#3D0F0C", "label": "#8E1F1A", "accent": "#FFE36E"},
    {"name": "bluesky",   "bg": "#9FD3FA", "fg": "#05294A", "label": "#1250A0", "accent": "#FFC93C"},
    {"name": "hydrangea", "bg": "#B7B8F5", "fg": "#1D1B4F", "label": "#3F3AA3", "accent": "#FFC93C"},
    {"name": "ocean",     "bg": "#0A6AA8", "fg": "#FFFFFF", "label": "#BDE4FF", "accent": "#FFD23F"},
    {"name": "sunset",    "bg": "#FFB86B", "fg": "#3A1A00", "label": "#8E3B00", "accent": "#E8364F"},
    # bright spring
    {"name": "sprout",    "bg": "#BFE7A1", "fg": "#17351A", "label": "#2F6B26", "accent": "#F28C28"},
    {"name": "peony",     "bg": "#F9BFD0", "fg": "#4A1027", "label": "#A12A55", "accent": "#F2B705"},
    {"name": "violet",    "bg": "#D2C0F5", "fg": "#2A1A57", "label": "#5B3BB0", "accent": "#F2B705"},
    {"name": "daffodil",  "bg": "#FFE98F", "fg": "#2F2700", "label": "#7A5F00", "accent": "#E8566A"},
    {"name": "robin",     "bg": "#A9E2E6", "fg": "#093540", "label": "#13646F", "accent": "#F28C28"},
    {"name": "lagoon",    "bg": "#1D7F7A", "fg": "#FFFFFF", "label": "#BFF0E8", "accent": "#FFD23F"},
    # festive fall
    {"name": "pumpkin",   "bg": "#F29A4A", "fg": "#2E1300", "label": "#6E2C00", "accent": "#7A1020"},
    {"name": "harvest",   "bg": "#ECBE4C", "fg": "#2E2000", "label": "#6E4A00", "accent": "#B3261E"},
    {"name": "apple",     "bg": "#A3202E", "fg": "#FFF3E6", "label": "#FFC9A8", "accent": "#F2B705"},
    {"name": "plum",      "bg": "#4E2347", "fg": "#FBEFF6", "label": "#E8B3D6", "accent": "#F29A4A"},
    {"name": "forest",    "bg": "#2E4B2C", "fg": "#F5F1E3", "label": "#C9DDA4", "accent": "#F29A4A"},
    {"name": "cider",     "bg": "#F6D7B0", "fg": "#3A1A05", "label": "#9A3F0E", "accent": "#C0392B"},
]
_BY_NAME = {t["name"]: t for t in ALMANAC_THEMES}
# Names repeat to weight the draw toward each season's look.
SEASON_THEMES = {   # cool winters, bright springs, very bright summers, festive falls
    "winter": ["frost", "frost", "sky", "sky", "slate", "ice", "seaglass", "pine", "harbor", "teal", "wintergreen"],
    "spring": ["sprout", "sprout", "peony", "violet", "daffodil", "robin", "lagoon", "bluesky"],
    "summer": ["aqua", "lemon", "watermelon", "bluesky", "hydrangea", "ocean", "sunset", "sand"],
    "fall":   ["pumpkin", "harvest", "apple", "plum", "forest", "cider", "cranberry", "mustard"],
}


def _season(day: dt.date) -> str:
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(day.month, "fall")


_THEME_EPOCH = dt.date(2026, 12, 1)
_THEME_V2 = dt.date(2026, 12, 12)        # cards before this posted under the first, looser rule
_OLD_WINTER = ["frost", "frost", "harbor", "storm", "sky", "sand", "seaglass"]
DARK = {"harbor", "storm", "teal", "wintergreen", "rust", "ocean", "lagoon", "apple", "plum", "forest"}
# About one card in three fades from its color into a neighbor (top-left to bottom-right).
GRADIENT_SHARE = 0.4
GRADIENT_TO = {   # fades stay inside the season's feel
    "winter": {"frost": "#DCE6F3", "sky": "#E3DEF0", "slate": "#E2E0EF", "ice": "#DCE8F5", "seaglass": "#DCE7F3",
               "pine": "#DCEAE2", "harbor": "#0E4C6E", "storm": "#1D3349", "teal": "#1D6A72", "wintergreen": "#2E5546"},
    "spring": {"sprout": "#FFEB99", "peony": "#D9C4F7", "violet": "#B5D8FA", "daffodil": "#C9EBA6", "robin": "#C7EBA8",
               "lagoon": "#2A9A86", "bluesky": "#B9E6C9"},
    "summer": {"aqua": "#C7F0C8", "lemon": "#FFC07A", "watermelon": "#FFD08A", "bluesky": "#A6EDE3",
               "hydrangea": "#F7B9D9", "ocean": "#1590B8", "sunset": "#FF9AA0", "sand": "#FFD7A8"},
    "fall":   {"pumpkin": "#EFBE52", "harvest": "#F2A35A", "apple": "#7C1424", "plum": "#6E2A43", "forest": "#4A5A26",
               "cider": "#F2C08E", "cranberry": "#F4D0B6", "mustard": "#F2C59A"},
}


def gradient(size: tuple, c1: str, c2: str, origin=(0.0, 0.0), scale: float = 1.0) -> Image.Image:
    """A soft diagonal fade over a 1080x1350 card. origin/scale place the card inside a bigger
    image (a Reel frame), so the fade carries on past the card's edges without a seam."""
    import numpy as np
    w, h = size
    x = (np.arange(w) - origin[0]) / (1080 * scale)
    y = (np.arange(h) - origin[1]) / (1350 * scale)
    t = np.clip(0.35 * x[None, :] + 0.65 * y[:, None], 0, 1)[..., None]
    a, b = np.array(hexrgb(c1), float), np.array(hexrgb(c2), float)
    return Image.fromarray((a + (b - a) * t).astype("uint8"), "RGB")
FAMILY = {"frost": "pale-blue", "sky": "pale-blue", "slate": "pale-blue", "seaglass": "green", "pine": "green",
          "meadow": "green", "olive": "green", "sand": "warm", "dune": "warm", "butter": "yellow",
          "sunflower": "yellow", "mustard": "yellow", "blush": "pink", "coral": "pink", "cranberry": "pink",
          "harbor": "navy", "storm": "navy", "lemon": "yellow", "daffodil": "yellow", "harvest": "yellow",
          "aqua": "aqua", "robin": "aqua", "bluesky": "pale-blue", "pumpkin": "orange", "sunset": "orange",
          "peony": "pink", "watermelon": "pink", "violet": "purple", "hydrangea": "purple"}   # too alike to sit side by side


def _pick_theme(d: dt.date, recent: list) -> str:
    """No color twice in three days (so a 3-wide grid never stacks one in a column), no two dark
    cards back to back, and no near-twins side by side."""
    rng = random.Random(d.toordinal() * 31 + 7)
    if d < _THEME_V2:
        pool = _OLD_WINTER if _season(d) == "winter" else SEASON_THEMES[_season(d)]
        return rng.choice([n for n in pool if not recent or n != recent[-1]])
    pool = SEASON_THEMES[_season(d)]
    prev = recent[-1] if recent else None
    for rule in (3, 1):    # relax only if the season's set is too small to satisfy everything
        ok = [n for n in pool if n not in recent[-rule:]
              and not (prev in DARK and n in DARK)
              and not (prev and FAMILY.get(n, n) == FAMILY.get(prev, prev))]
        if ok:
            return rng.choice(ok)
    return rng.choice([n for n in pool if n != prev])
_theme_cache: dict = {}


def almanac_theme(day: dt.date) -> dict:
    """The card colors for a day: a seasonal pick that stays clear of the last few days' colors."""
    if day in _theme_cache:
        return _theme_for(day)
    d = day - dt.timedelta(days=30) if day < _THEME_EPOCH else _THEME_EPOCH
    recent: list = []
    while d <= day:
        if d not in _theme_cache:
            _theme_cache[d] = _pick_theme(d, recent)
        recent = (recent + [_theme_cache[d]])[-3:]
        d += dt.timedelta(days=1)
    return _theme_for(day)


def _theme_for(day: dt.date) -> dict:
    t = dict(_BY_NAME[_theme_cache[day]])
    if day >= _THEME_V2 and random.Random(day.toordinal() * 71 + 5).random() < GRADIENT_SHARE:
        t["bg2"] = GRADIENT_TO[_season(day)].get(t["name"])
    return t


def _hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(rgb)


ART_SIZE, ART_CY = 430, 568   # the drawing on an almanac card (the Reels animate it in the same spot)


def render_almanac(e: dict, path: Path, brand: str = "Island Almanac", handle: str = "@island_almanac",
                   theme: dict | None = None, draw_art: bool = True, corner: str | None = None,
                   band: str | None = None) -> Path:
    """The 1080×1350 card. draw_art=False leaves the disc empty so a Reel can animate the drawing on it.

    For special-day Reels: corner replaces the date at top right ("LIGHTHOUSE DAY · 2 OF 5"), band adds
    a thin colour bar along the top, and e["when"] ("May 30,") replaces "On this day in"."""
    from . import art
    t = theme or almanac_theme(e["day"])
    bg, fg, lab = hexrgb(t["bg"]), hexrgb(t["fg"]), hexrgb(t["label"])
    muted = mix(t["fg"], t["bg"], 0.30)
    rule = mix(t["fg"], t["bg"], 0.78)
    disc = mix(t["bg"], t["fg"], 0.07)
    cv = Canvas(1080, 1350, bg)
    if t.get("bg2"):
        cv.img.paste(gradient(cv.img.size, t["bg"], t["bg2"], scale=SS))
    M = 84

    # header: seal logo (colors follow the theme), wordmark, tagline, date
    y = 62
    seal = art.seal(62 * SS, ring=False, navy=t["fg"], sand=t["bg"], accent=t["accent"])
    cv.img.paste(seal, (int(M * SS), int((y - 8) * SS)), seal)
    cv.text((M + 74, y + 30), brand, font("serif-sb", 44), fg, anchor="ls")
    cv.text((M + 76, y + 65), C.TAGLINE.upper(), font("sans-sb", 22), lab, anchor="ls", tracking=3.4)
    if band:
        cv.d.rectangle((0, 0, cv.w * SS, 22 * SS), fill=hexrgb(band))
    if corner:   # a special's name in a pill where the date usually sits
        room = cv.w - 2 * M - 74 - cv.width(brand, font("serif-sb", 44)) - 40     # clear of the wordmark
        size = 23
        while size > 17 and cv.width(corner.upper(), font("sans-sb", size), 2) + 44 > room:
            size -= 1                                      # a long name ("Indigenous Peoples' Day") steps down
        pf = font("sans-sb", size)
        pw = cv.width(corner.upper(), pf, 2) + 44
        cv.rrect((cv.w - M - pw, y - 6, cv.w - M, y + 40), 23, fill=fg)
        cv.text((cv.w - M - 22, y + 25), corner.upper(), pf, bg, anchor="rs", tracking=2)
    else:
        cv.text((cv.w - M, y + 30), e["day"].strftime("%B %-d").upper(), font("sans-sb", 38), fg,
                anchor="rs", tracking=2.5)
    cv.line((M, 150), (cv.w - M, 150), rule, 2)

    # kicker + big line
    if e["kind"] == "dated":
        label(cv, (M, 190), e.get("when") or "On this day in", color=lab, size=27)
        cv.text((M - 4, 350), str(e["year"]), font("serif-md", 150), fg, anchor="ls")
    else:
        label(cv, (M, 190), e["kicker"], color=lab, size=27)
        big = e["day"].strftime("%B %-d") if e["kind"] == "weather" else e["town"].replace("Island-wide", "The Vineyard")
        cv.text((M - 2, 330), big, fit_font(cv, big, "serif-md", 110, cv.w - 2 * M, 60), fg, anchor="ls")

    # the drawing sits right on the card (no backing disc)
    size, cx, cy = ART_SIZE, cv.w / 2, ART_CY
    im = None if not draw_art else art.image(e["art"], size * SS, navy=t["fg"], accent=t["accent"],
                                               fill=_hex(disc), sketch=e.get("sketch"))
    if im is not None:
        cv.img.paste(im, (int((cx - size / 2) * SS), int((cy - size / 2) * SS)), im)

    # the story, then its source as a readable line beneath it
    from .almanac import _source_name
    src = "\u2014 " + _source_name(e["source"]) if e.get("source") else ""
    for tsize, ssize, top in ((54, 30, 838), (51, 30, 834), (48, 29, 830), (45, 28, 826), (42, 27, 824), (38, 26, 822)):
        tf, sf = font("serif", tsize), font("serif-it", ssize)
        lines = wrap(cv, e["text"], tf, cv.w - 2 * M, 99)
        slines = wrap(cv, src, sf, cv.w - 2 * M, 2) if src else []
        lh, slh = tsize * 1.34, ssize * 1.3
        bottom = top + lh * (len(lines) - 1) + (18 + slh * len(slines) if slines else 0)
        if bottom <= 1188:
            break
    y = top
    for ln in lines:
        cv.text((M, y), ln, tf, fg, anchor="ls")
        y += lh
    y += 18 - lh + slh
    for ln in slines:
        cv.text((M, y), ln, sf, muted, anchor="ls")
        y += slh

    # footer: town chip and handle
    chip = e["town"].upper()
    cf = font("sans-sb", 25)
    cw = cv.width(chip, cf, 2) + 52
    cv.rrect((M, 1216, M + cw, 1268), 26, fill=fg)
    cv.text((M + 26, 1251), chip, cf, bg, anchor="ls", tracking=2)
    cv.text((cv.w - M, 1251), handle, font("sans-md", 27), lab, anchor="rs")
    return cv.save(path)
