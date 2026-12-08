"""Hand-drawn-style line illustrations for Island Almanac cards.

Each drawing is SVG markup inside a 400×400 box. Strokes use NAVY; a single
warm ACCENT detail (a sun, a flame, a lamp) gives each one a spot of color.
"""
from __future__ import annotations

import io
from functools import lru_cache

from PIL import Image

from . import config as C

_ISLAND = None  # filled lazily from the coastline asset


def _island_path() -> str:
    global _ISLAND
    if _ISLAND is None:
        import json
        import math
        geo = json.loads((C.PKG / "assets" / "sound_coast.json").read_text())["land"]
        polys = [p for p in geo["coordinates"]]
        # keep polygons whose centroid is south of the Sound (the Vineyard + Chappy)
        rings = []
        for poly in polys:
            ring = poly[0]
            cy = sum(p[1] for p in ring) / len(ring)
            if cy < 41.47 and len(ring) > 150:
                rings.append(ring)
        xs = [p[0] for r in rings for p in r]
        ys = [p[1] for r in rings for p in r]
        k = math.cos(math.radians(41.4))
        w, h = (max(xs) - min(xs)) * k, max(ys) - min(ys)
        s = 360 / max(w, h)
        ox, oy = (400 - w * s) / 2, (400 - h * s) / 2 + 30
        parts = []
        for r in rings:
            step = max(1, len(r) // 220)
            pts = r[::step]
            parts.append("M" + " L".join(f"{ox + (x - min(xs)) * k * s:.1f},{oy + (max(ys) - y) * s:.1f}"
                                         for x, y in pts) + " Z")
        _ISLAND = " ".join(parts)
    return _ISLAND


WAVES = '<path d="M40 352 q20 -12 40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0"/>'
SUN = '<circle cx="{x}" cy="{y}" r="{r}" class="a"/>'

DRAWINGS = {
    "lighthouse": WAVES + """
      <path d="M170 330 L182 130 L218 130 L230 330 Z"/>
      <path d="M176 230 L224 230 M173 280 L227 280 M179 180 L221 180"/>
      <rect x="176" y="96" width="48" height="34" rx="4"/>
      <path d="M168 96 L232 96 M172 96 L200 66 L228 96"/>
      <circle cx="200" cy="113" r="9" class="a"/>
      <path d="M232 110 L300 92 M232 118 L300 136 M168 110 L100 92 M168 118 L100 136" class="thin"/>
      <path d="M140 330 L260 330"/>""",
    "island": '<path d="{island}" class="island"/>'
              '<circle cx="330" cy="70" r="22" class="a"/>'
              '<path d="M318 108 q10 -6 20 0 M60 70 l8 -6 l8 6 M86 58 l8 -6 l8 6" class="thin"/>',
    "cottage": """
      <path d="M110 330 L110 200 L200 100 L290 200 L290 330 Z"/>
      <path d="M96 214 L200 98 L304 214"/>
      <path d="M118 206 q14 16 28 0 q14 16 28 0 q14 16 28 0 q14 16 28 0 q14 16 28 0 q14 16 28 0" class="thin"/>
      <path d="M180 330 L180 260 q20 -24 40 0 L220 330"/>
      <path d="M130 240 L160 240 L160 280 L130 280 Z M240 240 L270 240 L270 280 L240 280 Z"/>
      <path d="M190 170 q10 -16 20 0 L210 196 L190 196 Z"/>
      <circle cx="200" cy="150" r="7" class="a"/>
      <path d="M70 330 L330 330"/>""",
    "cliffs": WAVES + """
      <path d="M40 330 L60 250 L110 220 L150 180 L210 160 L260 175 L300 150 L360 170 L360 330"/>
      <path d="M70 290 q60 -20 120 -6 q60 14 160 -10 M80 250 q50 -12 90 -30 q50 -14 120 -6 q30 4 60 -10" class="thin"/>
      <circle cx="90" cy="100" r="30" class="a"/>
      <path d="M268 175 L268 118 L280 118 L280 162 M262 118 L286 118 L274 104 Z" class="thin"/>""",
    "ferry": WAVES + """
      <path d="M60 280 L340 280 L320 320 L84 320 Z"/>
      <path d="M100 280 L100 230 L300 230 L300 280 M130 230 L130 190 L260 190 L260 230"/>
      <path d="M120 255 h20 M160 255 h20 M200 255 h20 M240 255 h20 M150 210 h16 M186 210 h16 M222 210 h16"/>
      <path d="M210 190 L210 150 L238 150 L238 190"/>
      <rect x="210" y="150" width="28" height="12" class="a"/>
      <path d="M250 130 q14 -14 30 -8 q12 -18 32 -6" class="thin"/>""",
    "anchor": """
      <circle cx="200" cy="96" r="24"/>
      <path d="M200 120 L200 330 M150 160 L250 160"/>
      <path d="M90 250 q20 90 110 80 q90 10 110 -80"/>
      <path d="M78 262 L90 240 L108 256 M322 262 L310 240 L292 256"/>
      <circle cx="200" cy="96" r="9" class="a"/>
      <path d="M200 330 m-30 -4 q30 18 60 0" class="thin"/>""",
    "ship": WAVES + """
      <path d="M70 290 L330 290 L306 330 L96 330 Z"/>
      <path d="M200 290 L200 90 M130 290 L130 130 M270 290 L270 130"/>
      <path d="M200 100 q60 40 0 80 M200 190 q70 40 0 90 M130 140 q46 30 0 60 M130 210 q50 34 0 70 M270 140 q46 30 0 60 M270 210 q50 34 0 70"/>
      <path d="M200 90 l26 10 l-26 10" class="a"/>""",
    "barn": """
      <path d="M100 330 L100 200 L140 150 L260 150 L300 200 L300 330 Z"/>
      <path d="M90 206 L140 144 L260 144 L310 206"/>
      <path d="M160 330 L160 240 L240 240 L240 330 M160 240 L240 330 M240 240 L160 330"/>
      <path d="M185 190 L215 190 L215 214 L185 214 Z"/>
      <circle cx="320" cy="90" r="26" class="a"/>
      <path d="M40 330 L360 330 M60 330 q10 -30 20 0 M330 330 q10 -30 20 0" class="thin"/>""",
    "fin": WAVES + """
      <path d="M150 320 q30 -120 120 -200 q-20 90 10 200"/>
      <path d="M120 320 q40 -16 80 0 t80 0 t60 0" class="thin"/>
      <path d="M60 300 q20 -12 40 0 M300 300 q20 -12 40 0" class="thin"/>
      <circle cx="90" cy="96" r="24" class="a"/>""",
    "carousel": """
      <path d="M70 140 L200 70 L330 140 Z"/>
      <path d="M70 140 q22 20 43 0 q22 20 43 0 q22 20 43 0 q22 20 43 0 q22 20 43 0 q22 20 43 0" class="thin"/>
      <circle cx="200" cy="62" r="9" class="a"/>
      <path d="M200 150 L200 320 M100 160 L100 320 M300 160 L300 320"/>
      <ellipse cx="200" cy="240" rx="58" ry="26"/>
      <path d="M236 222 L256 178 L290 186 L284 202 L264 200 L254 228"/>
      <path d="M252 182 q-14 -6 -22 8 q-6 12 4 22" class="thin"/>
      <path d="M160 258 L146 298 M178 264 L184 300 M222 264 L214 300 M240 256 L262 292"/>
      <path d="M144 232 q-26 8 -22 40" class="thin"/>
      <path d="M60 320 L340 320 M80 340 L320 340"/>""",
    "newspaper": """
      <path d="M90 90 L310 90 L310 320 L90 320 Z"/>
      <path d="M110 130 L290 130" class="bold"/>
      <path d="M110 160 L290 160"/>
      <path d="M110 190 L190 190 M110 215 L190 215 M110 240 L190 240 M110 265 L190 265 M110 290 L190 290" class="thin"/>
      <rect x="210" y="185" width="80" height="70" class="a"/>
      <path d="M210 280 L290 280 M210 300 L270 300" class="thin"/>""",
    "tree": """
      <path d="M200 330 L200 200 M200 250 L160 210 M200 230 L245 190"/>
      <path d="M200 70 q-70 10 -80 70 q-40 20 -20 70 q20 40 70 30 q30 30 70 0 q60 10 70 -40 q20 -50 -30 -70 q-10 -60 -80 -60 Z"/>
      <circle cx="150" cy="140" r="8" class="a"/><circle cx="250" cy="170" r="8" class="a"/><circle cx="200" cy="120" r="8" class="a"/>
      <path d="M120 330 L280 330"/>""",
    "fair": """
      <circle cx="200" cy="170" r="110"/>
      <circle cx="200" cy="170" r="14" class="a"/>
      <path d="M200 60 L200 280 M90 170 L310 170 M122 92 L278 248 M278 92 L122 248" class="thin"/>
      <path d="M200 170 L150 330 M200 170 L250 330 M130 330 L270 330"/>
      <path d="M186 48 h28 v18 h-28 Z M296 156 h28 v18 h-28 Z M76 156 h28 v18 h-28 Z M186 274 h28 v18 h-28 Z"/>""",
    "train": """
      <path d="M80 270 L80 180 L190 180 L190 140 L250 140 L250 270 Z"/>
      <path d="M100 180 L100 130 L140 130 L140 180 M92 130 L148 130"/>
      <path d="M260 270 L310 270 L300 230 L250 230"/>
      <circle cx="120" cy="290" r="26"/><circle cx="210" cy="290" r="26"/>
      <rect x="205" y="155" width="30" height="30" class="a"/>
      <path d="M110 110 q-10 -30 20 -40 q10 -30 40 -20 q20 -24 50 -6" class="thin"/>
      <path d="M40 320 L360 320 M60 330 v-10 M110 330 v-10 M160 330 v-10 M210 330 v-10 M260 330 v-10 M310 330 v-10" class="thin"/>""",
    "sailboat": WAVES + """
      <path d="M200 70 L200 300"/>
      <path d="M205 80 q70 90 80 200 L205 280 Z"/>
      <path d="M195 110 q-50 80 -60 170 L195 280 Z"/>
      <path d="M100 300 L300 300 L276 330 L124 330 Z"/>
      <path d="M200 70 l30 10 l-30 10" class="a"/>""",
    "chicken": """
      <path d="M130 250 q-40 -60 10 -110 q20 -40 60 -30 q30 -40 60 -10 q10 24 -10 40 q50 30 40 90 q-10 60 -90 60 q-60 0 -70 -40 Z"/>
      <path d="M262 98 l24 6 l-22 12"/>
      <path d="M238 82 q6 -20 16 -8 q8 -18 16 0" class="a"/>
      <circle cx="240" cy="104" r="5" class="dot"/>
      <path d="M150 210 q40 30 90 -6" class="thin"/>
      <path d="M180 310 L170 340 M220 310 L230 340 M150 340 L190 340 M210 340 L250 340"/>""",
    "storm": """
      <path d="M110 200 q-50 0 -50 -40 q0 -40 50 -40 q10 -50 70 -50 q50 0 70 40 q60 -10 70 40 q10 50 -50 50 Z"/>
      <path d="M200 200 L170 270 L210 270 L180 340" class="accentline"/>
      <path d="M110 230 l-14 34 M150 230 l-14 34 M260 230 l-14 34 M300 230 l-14 34" class="thin"/>""",
    "thermometer": """
      <path d="M180 260 L180 90 q0 -24 20 -24 q20 0 20 24 L220 260"/>
      <circle cx="200" cy="290" r="38"/>
      <circle cx="200" cy="290" r="24" class="a"/>
      <rect x="194" y="150" width="12" height="130" class="a"/>
      <path d="M230 110 h20 M230 150 h20 M230 190 h20 M230 230 h20" class="thin"/>
      <circle cx="310" cy="96" r="24" class="a"/>""",
    "bird": """
      <path d="M100 250 q0 -90 90 -100 q20 -50 60 -40 q30 10 20 40 q40 40 20 100 q-20 50 -90 50 q-70 0 -100 -50 Z"/>
      <path d="M272 110 l26 4 l-24 14"/>
      <circle cx="252" cy="118" r="5" class="dot"/>
      <path d="M210 120 q-16 -40 -40 -40 M222 116 q-6 -44 -30 -52" class="thin"/>
      <circle cx="330" cy="70" r="22" class="a"/>
      <path d="M170 300 L160 340 M210 300 L220 340 M40 340 L360 340"/>""",
    "fish": WAVES + """
      <path d="M80 200 q100 -90 200 0 q-100 90 -200 0 Z"/>
      <path d="M280 200 L330 160 L330 240 Z"/>
      <circle cx="120" cy="190" r="7" class="dot"/>
      <path d="M160 170 q20 30 0 60 M200 166 q20 34 0 68" class="thin"/>
      <path d="M150 140 q30 -20 60 -6" class="thin"/>
      <circle cx="320" cy="90" r="22" class="a"/>""",
    "plane": """
      <path d="M60 200 L300 200 q40 0 40 20 q0 20 -40 20 L60 240 q-20 -20 0 -40 Z"/>
      <path d="M170 200 L210 110 L240 110 L230 200 M170 240 L210 330 L240 330 L230 240"/>
      <path d="M60 200 L40 150 L70 150 L100 200"/>
      <circle cx="320" cy="220" r="8" class="a"/>
      <path d="M110 220 h20 M150 220 h20 M190 220 h20 M230 220 h20 M270 220 h20" class="thin"/>""",
    "flame": """
      <path d="M200 70 q60 70 60 140 q0 80 -60 100 q-60 -20 -60 -100 q0 -40 30 -70 q0 40 20 50 q-10 -60 10 -120 Z"/>
      <path d="M200 200 q30 30 20 70 q-10 30 -20 30 q-10 0 -20 -30 q-6 -30 20 -70 Z" class="a"/>
      <path d="M80 330 L320 330 M120 330 L140 300 L260 300 L280 330" class="thin"/>""",
    "lantern": """
      <path d="M200 60 L200 100"/>
      <path d="M140 110 q60 -20 120 0 q20 80 0 160 q-60 20 -120 0 q-20 -80 0 -160 Z"/>
      <path d="M150 150 q50 10 100 0 M146 200 q54 10 108 0 M150 250 q50 10 100 0" class="thin"/>
      <ellipse cx="200" cy="200" rx="34" ry="54" class="a"/>
      <path d="M180 290 L220 290 L210 320 L190 320 Z"/>
      <path d="M60 60 L340 60" class="thin"/>""",
    "snow": """
      <path d="M200 80 L200 320 M96 140 L304 260 M96 260 L304 140"/>
      <path d="M176 104 L200 128 L224 104 M176 296 L200 272 L224 296" class="thin"/>
      <path d="M110 170 L142 158 L130 126 M290 230 L258 242 L270 274" class="thin"/>
      <path d="M110 230 L142 242 L130 274 M290 170 L258 158 L270 126" class="thin"/>
      <circle cx="200" cy="200" r="16" class="a"/>""",
    "flag": """
      <path d="M110 340 L110 60"/>
      <path d="M110 70 q60 -24 110 0 q50 24 110 0 L330 210 q-60 24 -110 0 q-50 -24 -110 0"/>
      <path d="M220 108 L229 132 L254 132 L234 147 L241 171 L220 157 L199 171 L206 147 L186 132 L211 132 Z" class="a"/>
      <path d="M80 340 L140 340"/>""",
}

_STYLE = """<style>
  path, rect, circle, ellipse {{ fill: none; stroke: {navy}; stroke-width: 7; stroke-linecap: round; stroke-linejoin: round; }}
  .thin {{ stroke-width: 4; }}
  .bold {{ stroke-width: 12; }}
  .a {{ fill: {accent}; stroke: {navy}; stroke-width: 5; }}
  .dot {{ fill: {navy}; }}
  .island {{ fill: {fill}; }}
  .accentline {{ stroke: {accent}; stroke-width: 12; }}
</style>"""


def svg(name: str, navy: str = C.NAVY, accent: str = C.ACCENT, fill: str = "none") -> str:
    body = DRAWINGS.get(name, DRAWINGS["island"])
    if "{island}" in body:
        body = body.replace("{island}", _island_path())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">'
            f'{_STYLE.format(navy=navy, accent=accent, fill=fill)}{body}</svg>')


@lru_cache(maxsize=64)
def image(name: str, size: int, navy: str = C.NAVY, accent: str = C.ACCENT, fill: str = "none") -> Image.Image:
    import cairosvg
    png = cairosvg.svg2png(bytestring=svg(name, navy, accent, fill).encode(), output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


NAMES = sorted(DRAWINGS)


def seal_svg(top: str = "ISLAND ALMANAC", bottom: str = "MARTHA'S VINEYARD", ring: bool = True,
             navy: str = C.NAVY, sand: str = C.SAND, accent: str = C.ACCENT) -> str:
    """Island Almanac logo: the Vineyard's real coastline in a navy seal."""
    text = ""
    scale = 0.80
    if ring:
        scale = 0.64
        text = f"""
  <circle cx="200" cy="200" r="146" fill="none" stroke="{sand}" stroke-width="2"/>
  <defs>
    <path id="top" d="M38,200 A162,162 0 0,1 362,200"/>
    <path id="bot" d="M19,200 A181,181 0 0,0 381,200"/>
  </defs>
  <text font-family="Lora" font-weight="600" font-size="28" letter-spacing="5" fill="{sand}" text-anchor="middle">
    <textPath xlink:href="#top" startOffset="50%">{top}</textPath></text>
  <text font-family="Lora" font-weight="600" font-size="22" letter-spacing="5" fill="{sand}" text-anchor="middle">
    <textPath xlink:href="#bot" startOffset="50%">{bottom.replace("'", "&#8217;")}</textPath></text>
  <circle cx="26" cy="200" r="4" fill="{accent}"/><circle cx="374" cy="200" r="4" fill="{accent}"/>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 400 400" width="400" height="400">
  <circle cx="200" cy="200" r="198" fill="{navy}"/>{text}
  <g transform="translate(200 205) scale({scale}) translate(-200 -200)"><path d="{_island_path()}" fill="{sand}"/></g>
  <circle cx="{200 + 70 * scale / 0.64:.0f}" cy="{200 - 62 * scale / 0.64:.0f}" r="{13 * scale / 0.64:.0f}" fill="{accent}"/>
</svg>"""


@lru_cache(maxsize=32)
def seal(size: int, ring: bool = True, navy: str = C.NAVY, sand: str = C.SAND, accent: str = C.ACCENT) -> Image.Image:
    import cairosvg
    svg_text = seal_svg(ring=ring, navy=navy, sand=sand, accent=accent)
    png = cairosvg.svg2png(bytestring=svg_text.encode(), output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


# ---- animation: the drawing sketches itself -------------------------------

@lru_cache(maxsize=32)
def _elements(name: str) -> tuple:
    """(tag, attrs, classes, stroke length) for each element of a drawing, in drawing order."""
    import math
    import xml.etree.ElementTree as ET
    from svgpathtools import parse_path
    body = DRAWINGS.get(name, DRAWINGS["island"])
    if "{island}" in body:
        body = body.replace("{island}", _island_path())
    out = []
    for el in ET.fromstring(f"<g>{body}</g>"):
        a = dict(el.attrib)
        f = lambda k, d=0.0: float(a.get(k, d))
        if el.tag == "path":
            try:
                length = parse_path(a["d"]).length(error=1e-3)
            except Exception:
                length = 2000.0
        elif el.tag == "circle":
            length = 2 * math.pi * f("r")
        elif el.tag == "ellipse":
            rx, ry = f("rx"), f("ry")
            length = math.pi * (3 * (rx + ry) - math.sqrt((3 * rx + ry) * (rx + 3 * ry)))
        else:  # rect
            length = 2 * (f("width") + f("height"))
        out.append((el.tag, tuple(a.items()), tuple(a.get("class", "").split()), max(length, 1.0)))
    return tuple(out)


def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def svg_progress(name: str, p: float, navy: str = C.NAVY, accent: str = C.ACCENT, fill: str = "none") -> str:
    """The drawing at progress p (0 = blank, 1 = finished).

    Strokes ink in one after another (each takes a share of the first 80%,
    overlapping its neighbours a little); colored fills fade in at the end.
    """
    from xml.sax.saxutils import quoteattr
    els = _elements(name)
    n = len(els)
    draw_end, overlap = 0.80, 1.8
    slot = draw_end / (n + overlap - 1)
    fill_p = _ease((p - 0.72) / 0.28)
    parts = []
    for i, (tag, attrs, classes, length) in enumerate(els):
        q = _ease((p - i * slot) / (slot * overlap))
        if q <= 0:
            continue
        a = dict(attrs)
        style = (f"stroke-dasharray:{length + 2:.1f} {length + 2:.1f};"
                 f"stroke-dashoffset:{(length + 2) * (1 - q):.1f};")
        if {"a", "dot", "island"} & set(classes):
            style += f"fill-opacity:{fill_p:.3f};"
        a["style"] = style
        attr = " ".join(f"{k}={quoteattr(v)}" for k, v in a.items())
        parts.append(f"<{tag} {attr}/>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">'
            f'{_STYLE.format(navy=navy, accent=accent, fill=fill)}{"".join(parts)}</svg>')


def image_progress(name: str, p: float, size: int, navy: str = C.NAVY, accent: str = C.ACCENT,
                   fill: str = "none") -> Image.Image:
    import cairosvg
    if p >= 1:
        return image(name, size, navy, accent, fill)
    png = cairosvg.svg2png(bytestring=svg_progress(name, p, navy, accent, fill).encode(),
                           output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")
