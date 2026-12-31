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
      <path d="M80 296 L320 296 L300 326 L100 326 Z"/>
      <path d="M140 296 L140 112 M200 296 L200 92 M260 296 L260 112 M320 296 L356 268"/>
      <path d="M110 130 Q140 142 170 130 L166 180 Q140 192 114 180 Z M106 198 Q140 210 174 198 L170 252 Q140 264 110 252 Z M170 130 Q200 142 230 130 L226 180 Q200 192 174 180 Z M166 198 Q200 210 234 198 L230 252 Q200 264 170 252 Z M230 130 Q260 142 290 130 L286 180 Q260 192 234 180 Z M226 198 Q260 210 294 198 L290 252 Q260 264 230 252 Z" class="thin"/>
      <path d="M200 92 L222 100 L200 108 Z" class="a"/>""",
    "submarine": WAVES + """
      <path d="M56 262 Q70 226 120 226 L300 226 Q344 230 350 262 Q344 294 300 298 L120 298 Q70 298 56 262 Z"/>
      <path d="M172 226 L180 168 L246 168 L252 226 M206 168 L206 118 L232 118"/>
      <path d="M350 262 L374 236 L374 288 Z"/>
      <path d="M40 150 L128 238 M40 200 L100 258 M90 150 L60 232 M128 176 L84 250" class="thin"/>
      <circle cx="232" cy="118" r="9" class="a"/>""",
    "piano": """
      <path d="M90 120 L310 120 L310 330 L90 330 Z M76 216 L324 216 L324 250 L76 250 Z M80 120 L320 120"/>
      <path d="M104 216 L104 250 M132 216 L132 250 M160 216 L160 250 M188 216 L188 250 M216 216 L216 250 M244 216 L244 250 M272 216 L272 250 M300 216 L300 250" class="thin"/>
      <path d="M160 200 L160 150 Q180 142 200 152 Q220 142 240 150 L240 200 M200 152 L200 200 M186 330 L186 306 M214 330 L214 306" class="thin"/>
      <path d="M284 86 L284 48 L312 42 L312 78"/>
      <circle cx="276" cy="88" r="9" class="a"/><circle cx="304" cy="80" r="9" class="a"/>""",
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
    "bird": WAVES + """
      <rect x="230" y="232" width="44" height="100" rx="4"/>
      <path d="M230 264 L274 272 M230 278 L274 286" class="thin"/>
      <path d="M206 222 C214 198 250 188 290 198 L332 188 L308 208 C298 224 252 232 222 228 Z"/>
      <circle cx="210" cy="196" r="16"/>
      <path d="M195 196 L170 202 L195 206 Z" class="a"/>
      <circle cx="206" cy="192" r="2.5" class="dot"/>
      <path d="M238 210 Q272 198 308 202 M246 228 L246 234 M264 228 L264 234" class="thin"/>
      <path d="M90 120 q12 -12 24 0 q12 -12 24 0 M300 100 q10 -10 20 0 q10 -10 20 0" class="thin"/>""",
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

# ---- second set: 20 more island subjects + weather ------------------------
DRAWINGS.update({
    "gingerbread": """
      <path d="M110 330 L110 190 L200 82 L290 190 L290 330"/>
      <path d="M80 330 L320 330"/>
      <path d="M110 190 q15 16 30 0 t30 0 t30 0 t30 0 t30 0 t30 0" class="thin"/>
      <path d="M182 168 L182 144 Q200 114 218 144 L218 168 Z" class="a"/>
      <path d="M176 330 L176 266 Q200 230 224 266 L224 330 M200 248 L200 330" class="thin"/>
      <path d="M126 236 L274 236 M138 236 L138 214 M162 236 L162 214 M238 236 L238 214 M262 236 L262 214 M126 214 L274 214" class="thin"/>
      <rect x="128" y="262" width="30" height="44" rx="3" class="thin"/>
      <rect x="242" y="262" width="30" height="44" rx="3" class="thin"/>""",
    "tabernacle": """
      <path d="M60 320 L340 320"/>
      <path d="M66 250 L200 182 L334 250"/>
      <rect x="160" y="140" width="80" height="42"/>
      <path d="M148 140 L200 104 L252 140"/>
      <path d="M200 104 L200 64 M186 80 L214 80"/>
      <path d="M90 250 L90 320 M145 250 L145 320 M200 250 L200 320 M255 250 L255 320 M310 250 L310 320"/>
      <path d="M90 284 Q117 262 145 284 Q172 262 200 284 Q227 262 255 284 Q282 262 310 284" class="thin"/>
      <circle cx="200" cy="161" r="12" class="a"/>""",
    "gayhead": WAVES + """
      <path d="M10 296 Q50 262 92 226 Q130 190 176 172 L246 160 Q268 158 280 168 L290 190 L284 210 L302 236 L296 256 L318 282 L338 296"/>
      <path d="M8 296 L392 296"/>
      <path d="M96 232 Q170 214 246 222 Q272 224 296 232" class="accentline"/>
      <path d="M60 262 Q150 248 240 256 Q280 260 310 268" class="thin"/>
      <path d="M270 176 q-4 16 2 30 M282 240 q-6 14 0 28 M250 272 q-4 12 2 22" class="thin"/>
      <path d="M338 296 q14 -10 28 -4 q12 6 26 0" class="thin"/>
      <path d="M120 200 l-4 -11 M127 196 l2 -12 M60 252 l-4 -10 M66 248 l2 -11" class="thin"/>
      <path d="M196 168 L199 120 L217 120 L220 164"/>
      <rect x="197" y="100" width="22" height="20" rx="3"/>
      <path d="M193 100 L208 86 L223 100"/>
      <circle cx="208" cy="110" r="5" class="a"/>
      <path d="M226 106 L274 92 M226 114 L274 128" class="thin"/>""",
    "chappyferry": WAVES + """
      <path d="M64 274 L336 274 L316 306 L84 306 Z"/>
      <rect x="184" y="196" width="34" height="44" rx="4"/>
      <path d="M176 196 L226 196 M201 240 L201 274"/>
      <path d="M92 274 L92 252 L106 252 L118 232 L150 232 L164 252 L174 252 L174 274" class="thin"/>
      <circle cx="112" cy="270" r="8" class="dot"/><circle cx="156" cy="270" r="8" class="dot"/>
      <path d="M228 274 L228 252 L242 252 L254 232 L286 232 L300 252 L310 252 L310 274 Z" class="a"/>
      <circle cx="248" cy="272" r="8" class="dot"/><circle cx="292" cy="272" r="8" class="dot"/>""",
    "whale": WAVES + """
      <path d="M188 304 C192 256 194 214 196 184 C160 180 118 162 96 124 C140 144 172 150 200 162 C228 150 260 144 304 124 C282 162 240 180 204 184 C206 214 208 256 212 304"/>
      <path d="M110 304 q22 -12 44 0 t44 0 t44 0 t44 0 t44 0"/>
      <path d="M200 162 L200 184" class="thin"/>
      <circle cx="140" cy="96" r="8" class="a"/><circle cx="262" cy="90" r="10" class="a"/><circle cx="200" cy="78" r="7" class="a"/>""",
    "quahog": """
      <path d="M60 318 L340 318"/>
      <path d="M200 160 C270 160 320 210 320 250 C320 280 280 296 200 296 C120 296 80 280 80 250 C80 210 130 160 200 160 Z"/>
      <path d="M200 160 C252 160 290 197 290 227 C290 250 260 262 200 262 C140 262 110 250 110 227 C110 197 148 160 200 160 Z M200 160 C235 160 260 185 260 205 C260 220 240 228 200 228 C160 228 140 220 140 205 C140 185 165 160 200 160 Z" class="thin"/>
      <path d="M186 162 q14 -14 28 0"/>
      <path d="M96 270 C124 290 160 296 200 296 C240 296 276 290 304 270" class="accentline"/>""",
    "cranberry": """
      <path d="M110 330 C140 270 180 200 270 112"/>
      <path d="M168 236 q-34 -8 -44 -42 q36 6 44 42 Z" class="thin"/>
      <path d="M222 166 q-6 -34 22 -56 q10 36 -22 56 Z" class="thin"/>
      <path d="M146 276 q32 8 54 -14 q-36 -12 -54 14 Z" class="thin"/>
      <path d="M190 212 L196 238 M230 172 L234 198 M246 150 L262 166" class="thin"/>
      <circle cx="196" cy="254" r="17" class="a"/>
      <circle cx="236" cy="214" r="15" class="a"/>
      <circle cx="270" cy="180" r="13" class="a"/>""",
    "sheep": """
      <path d="M70 322 L330 322"/>
      <path d="M140 196 q14 -24 40 -16 q18 -20 44 -6 q28 -8 36 20 q22 14 6 36 q10 26 -18 30 q-12 20 -38 10 q-20 16 -42 2 q-26 8 -38 -14 q-24 -10 -12 -34 q-10 -22 22 -28 Z"/>
      <path d="M156 268 L156 320 M186 276 L186 320 M224 276 L224 320 M252 270 L252 320"/>
      <ellipse cx="284" cy="214" rx="20" ry="28" class="dot"/>
      <path d="M270 196 L248 186"/>
      <circle cx="104" cy="104" r="24" class="a"/>""",
    "stonewall": """
      <path d="M30 320 L370 320"/>
      <path d="M40 320 L40 288 Q44 270 62 268 L338 262 Q356 264 358 282 L360 320"/>
      <path d="M40 292 Q120 286 200 292 T360 290" class="thin"/>
      <path d="M86 268 q-6 12 0 24 M140 266 q6 12 0 26 M196 266 q-6 12 2 26 M250 264 q6 14 -2 28 M306 263 q-6 14 2 28" class="thin"/>
      <path d="M64 292 q6 14 -2 28 M116 290 q-6 16 2 30 M168 292 q6 14 0 28 M224 292 q-6 14 2 28 M280 291 q6 14 -2 29 M332 290 q-6 16 2 30" class="thin"/>
      <path d="M90 262 L90 200 M90 214 q-30 -6 -30 -34 q0 -32 30 -34 q30 2 30 34 q0 28 -30 34"/>
      <path d="M150 240 q40 -10 80 -4 q50 6 110 -6" class="thin"/>
      <circle cx="300" cy="120" r="20" class="a"/>""",
    "heathhen": """
      <path d="M100 326 L304 326"/>
      <path d="M110 268 C110 220 160 190 220 196 C246 168 284 164 298 186 C306 200 298 212 284 214 C290 240 270 280 220 290 C170 298 120 296 110 268 Z"/>
      <path d="M282 174 L264 128 M292 172 L286 126"/>
      <path d="M300 186 L316 192 L300 198" class="thin"/>
      <circle cx="288" cy="182" r="4" class="dot"/>
      <circle cx="270" cy="226" r="14" class="a"/>
      <path d="M152 240 q20 -8 40 0 M164 262 q20 -8 40 0 M190 220 q20 -8 40 0" class="thin"/>
      <path d="M112 264 L76 236 M114 256 L82 222"/>
      <path d="M192 292 L186 326 M226 288 L232 326"/>""",
    "grapes": """
      <path d="M208 134 C206 110 196 96 180 84"/>
      <path d="M222 132 C232 92 280 82 312 98 C302 130 270 148 230 138 Z" class="a"/>
      <path d="M230 134 L290 104" class="thin"/>
      <circle cx="160" cy="152" r="17"/><circle cx="194" cy="152" r="17"/><circle cx="228" cy="152" r="17"/>
      <circle cx="176" cy="182" r="17"/><circle cx="210" cy="182" r="17"/><circle cx="244" cy="178" r="15"/>
      <circle cx="192" cy="212" r="17"/><circle cx="226" cy="210" r="16"/>
      <circle cx="208" cy="242" r="16"/><circle cx="210" cy="272" r="14"/>
      <path d="M186 96 q-22 -4 -24 -22 q12 -4 14 8" class="thin"/>""",
    "lobsterpot": """
      <path d="M50 318 L350 318"/>
      <rect x="80" y="210" width="190" height="104" rx="6"/>
      <path d="M118 210 L118 314 M156 210 L156 314 M194 210 L194 314 M232 210 L232 314 M80 262 L270 262" class="thin"/>
      <ellipse cx="137" cy="236" rx="14" ry="11" class="thin"/>
      <path d="M270 236 C302 226 312 180 300 150" class="thin"/>
      <path d="M288 150 L312 150 L318 108 Q300 92 282 108 Z" class="a"/>
      <path d="M284 128 L316 128" class="thin"/>""",
    "captainhouse": """
      <path d="M70 330 L330 330"/>
      <rect x="100" y="180" width="200" height="150"/>
      <path d="M90 180 L132 132 L268 132 L310 180"/>
      <path d="M160 132 L160 108 L240 108 L240 132"/>
      <path d="M176 108 L176 132 M192 108 L192 132 M208 108 L208 132 M224 108 L224 132" class="thin"/>
      <path d="M132 132 L132 102 L150 102 L150 132 M250 132 L250 102 L268 102 L268 132"/>
      <rect x="120" y="200" width="26" height="34" class="thin"/><rect x="160" y="200" width="26" height="34" class="thin"/>
      <rect x="214" y="200" width="26" height="34" class="thin"/><rect x="254" y="200" width="26" height="34" class="thin"/>
      <rect x="120" y="262" width="26" height="34" class="thin"/><rect x="254" y="262" width="26" height="34" class="thin"/>
      <rect x="184" y="270" width="32" height="60" class="thin"/>
      <path d="M184 270 Q200 248 216 270 Z" class="a"/>""",
    "compass": """
      <circle cx="200" cy="206" r="112"/>
      <circle cx="200" cy="206" r="84" class="thin"/>
      <path d="M200 86 L220 186 L320 206 L220 226 L200 326 L180 226 L80 206 L180 186 Z"/>
      <path d="M200 86 L220 186 L200 206 L180 186 Z" class="a"/>
      <path d="M200 206 L246 160 M200 206 L154 252 M200 206 L246 252 M200 206 L154 160" class="thin"/>
      <path d="M190 64 L190 40 L210 64 L210 40" class="thin"/>""",
    "bike": """
      <path d="M50 330 L350 330"/>
      <circle cx="120" cy="272" r="54"/><circle cx="284" cy="272" r="54"/>
      <path d="M120 272 L198 272 L176 196 Z M176 196 L264 200 L198 272 M264 200 L284 272"/>
      <path d="M264 200 L258 178 L284 172"/>
      <path d="M160 190 L192 190"/>
      <circle cx="198" cy="272" r="12" class="a"/>""",
    "flower": """
      <path d="M200 214 C212 268 244 302 306 330"/>
      <path d="M250 300 q10 -34 44 -40 q-4 36 -44 40 Z" class="thin"/>
      <path d="M200 192 C168 160 170 110 190 96 L200 106 L210 96 C230 110 232 160 200 192 Z" class="island"/>
      <path d="M200 192 C168 160 170 110 190 96 L200 106 L210 96 C230 110 232 160 200 192 Z" transform="rotate(90 200 200)" class="island"/>
      <path d="M200 192 C168 160 170 110 190 96 L200 106 L210 96 C230 110 232 160 200 192 Z" transform="rotate(180 200 200)" class="island"/>
      <path d="M200 192 C168 160 170 110 190 96 L200 106 L210 96 C230 110 232 160 200 192 Z" transform="rotate(270 200 200)" class="island"/>
      <circle cx="200" cy="200" r="16" class="a"/>""",
    "scroll": """
      <path d="M120 100 L290 100 L290 310 L120 310 Z"/>
      <path d="M120 100 C98 100 98 130 120 130 M290 310 C312 310 312 280 290 280"/>
      <path d="M146 146 L264 146 M146 174 L264 174 M146 202 L264 202 M146 230 L230 230" class="thin"/>
      <path d="M240 290 L232 330 L246 320 L254 334 L258 292" class="thin"/>
      <circle cx="250" cy="270" r="22" class="a"/>""",
    "book": """
      <path d="M200 140 C160 120 110 120 70 134 L70 300 C110 286 160 286 200 306 C240 286 290 286 330 300 L330 134 C290 120 240 120 200 140 Z"/>
      <path d="M200 140 L200 306"/>
      <path d="M96 166 C126 158 156 158 180 168 M96 196 C126 188 156 188 180 198 M96 226 C126 218 156 218 180 228 M96 256 C126 248 156 248 180 258" class="thin"/>
      <path d="M220 168 C244 158 274 158 304 166 M220 198 C244 188 274 188 304 196" class="thin"/>
      <path d="M264 124 L282 124 L282 338 L273 326 L264 338 Z" class="a"/>""",
    "lens": """
      <path d="M134 300 C120 220 140 150 200 108 C260 150 280 220 266 300 Z"/>
      <path d="M160 300 L240 300 L232 336 L168 336 Z"/>
      <path d="M170 140 L230 140 M150 170 L250 170 M138 200 L262 200 M134 250 L266 250 M134 278 L266 278" class="thin"/>
      <ellipse cx="200" cy="224" rx="44" ry="18" class="a"/>
      <path d="M118 222 L66 212 M282 222 L334 212 M120 238 L70 252 M280 238 L330 252" class="thin"/>""",
    "umbrella": """
      <path d="M60 320 L340 320"/>
      <path d="M200 138 L200 320"/>
      <path d="M90 196 C112 132 288 132 310 196 Q290 182 270 196 Q250 182 230 196 Q210 182 190 196 Q170 182 150 196 Q130 182 110 196 Q100 186 90 196 Z" class="a"/>
      <path d="M200 140 L150 196 M200 140 L250 196 M200 140 L110 196 M200 140 L290 196" class="thin"/>
      <path d="M224 302 L324 302 L306 318 L206 318 Z" class="thin"/>
      <circle cx="200" cy="132" r="6" class="dot"/>""",
    "sun": WAVES + """
      <circle cx="200" cy="190" r="56" class="a"/>
      <path d="M200 100 L200 72 M200 280 L200 308 M110 190 L82 190 M290 190 L318 190 M136 126 L116 106 M264 126 L284 106 M136 254 L116 274 M264 254 L284 274" class="thin"/>""",
    "rain": """
      <path d="M120 222 C88 222 88 172 128 170 C134 130 190 120 210 150 C240 128 292 148 282 190 C312 196 308 222 280 222 Z"/>
      <path d="M140 250 L128 280 M190 250 L178 280 M240 250 L228 280 M164 292 L152 322 M214 292 L202 322 M264 292 L252 322" class="thin"/>
      <path d="M270 246 q-12 18 0 26 q12 -8 0 -26 Z" class="a"/>
      <path d="M118 294 q-12 18 0 26 q12 -8 0 -26 Z" class="a"/>""",
})


# ---- third set: island places, so a story shows where it happened ---------
DRAWINGS.update({
    "greatplain": """
      <path d="M30 318 L370 318"/>
      <path d="M40 318 q14 -26 30 -14 q10 -22 30 -8 q14 -20 32 -4 q12 -18 30 0 q16 -20 34 -2" class="thin"/>
      <path d="M232 318 q10 -20 26 -10 q14 -16 28 -2 q12 -14 30 2 q10 -10 22 4" class="thin"/>
      <path d="M96 318 L96 236 M96 250 L76 238 M96 262 L118 246 M96 240 q-18 -22 0 -40 q18 18 0 40"/>
      <path d="M318 318 L318 226 M318 244 L300 232 M318 258 L338 244 M318 230 q-20 -24 0 -44 q20 20 0 44"/>
      <path d="M190 300 q-14 -30 4 -52 q4 22 14 26 q4 -26 20 -40 q-2 30 12 40 q8 -10 6 -24 q18 22 4 50 Z" class="a"/>
      <path d="M214 226 q-28 -26 -4 -52 q22 -24 -6 -52 M236 214 q20 -30 46 -34 q30 -6 34 -36" class="thin"/>""",
    "campground": """
      <path d="M30 326 L370 326"/>
      <path d="M54 326 L54 226 L104 168 L154 226 L154 326 M54 226 q12 12 25 0 t25 0 t25 0 t25 0"/>
      <path d="M90 326 L90 278 q14 -20 28 0 L118 326 M92 200 q12 -18 24 0 L116 214 L92 214 Z" class="thin"/>
      <path d="M154 326 L154 206 L210 140 L266 206 L266 326 M154 206 q14 14 28 0 t28 0 t28 0 t28 0"/>
      <path d="M194 326 L194 268 q16 -24 32 0 L226 326 M166 236 L254 236 L254 254 L166 254 Z" class="thin"/>
      <path d="M198 186 L198 168 q12 -20 24 0 L222 186 Z" class="a"/>
      <path d="M266 326 L266 230 L312 178 L358 230 L358 326 M266 230 q11 11 23 0 t23 0 t23 0 t23 0"/>
      <path d="M298 326 L298 282 q14 -18 28 0 L326 326" class="thin"/>""",
    "millpond": """
      <path d="M40 250 L360 250"/>
      <path d="M60 280 q30 -8 60 0 t60 0 M180 300 q30 -8 60 0 t60 0 M90 326 q30 -8 60 0 t60 0 t60 0" class="thin"/>
      <path d="M206 250 L206 150 L262 108 L318 150 L318 250 Z"/>
      <path d="M196 158 L262 100 L328 158"/>
      <path d="M232 250 L232 206 L256 206 L256 250 M282 178 L302 178 L302 200 L282 200 Z" class="thin"/>
      <path d="M206 214 L160 214 L150 250" class="thin"/>
      <path d="M100 250 L100 176 M100 186 q-36 -10 -36 -42 q0 -40 38 -44 q38 4 38 44 q0 32 -38 42"/>
      <circle cx="300" cy="66" r="18" class="a"/>""",
    "menemsha": """
      <path d="M30 262 L370 262"/>
      <path d="M60 262 L60 326 M110 262 L110 326 M160 262 L160 326 M210 262 L210 326" class="thin"/>
      <path d="M44 262 L44 196 L86 164 L128 196 L128 262 M150 262 L150 206 L188 178 L226 206 L226 262"/>
      <path d="M66 262 L66 222 L90 222 L90 262 M170 230 L200 230 L200 252 L170 252 Z" class="thin"/>
      <rect x="98" y="208" width="18" height="18" class="a"/>
      <path d="M248 300 L360 300 L346 326 L262 326 Z"/>
      <path d="M290 300 L290 248 L322 248 L322 300 M296 248 L296 190 M296 204 L340 240" class="thin"/>
      <path d="M236 342 q18 -10 36 0 t36 0 t36 0 t36 0" class="thin"/>
      <path d="M270 140 q12 -12 24 0 q12 -12 24 0" class="thin"/>""",
    "iceharbor": """
      <path d="M176 280 L184 146 L216 146 L224 280"/>
      <rect x="180" y="114" width="40" height="32" rx="4"/>
      <path d="M172 114 L228 114 M176 114 L200 88 L224 114"/>
      <circle cx="200" cy="130" r="8" class="a"/>
      <path d="M130 280 L270 280 L280 300 L120 300 Z"/>
      <path d="M40 318 L104 314 L124 332 L60 336 Z M150 324 L230 320 L246 338 L142 342 Z M262 316 L350 318 L340 336 L270 334 Z" class="thin"/>
      <path d="M84 120 L84 168 M64 132 L104 156 M64 156 L104 132 M316 80 L316 116 M300 89 L332 107 M300 107 L332 89" class="thin"/>""",
    "edgartownlight": WAVES + """
      <path d="M178 300 L186 152 L214 152 L222 300 Z"/>
      <path d="M172 152 L228 152"/>
      <rect x="183" y="120" width="34" height="32" rx="3"/>
      <path d="M178 120 L200 98 L222 120"/>
      <circle cx="200" cy="136" r="7" class="a"/>
      <path d="M226 132 L290 116 M226 140 L290 156" class="thin"/>
      <path d="M120 300 L280 300"/>
      <path d="M40 326 q60 -26 110 -26 M250 300 q60 0 110 26" class="thin"/>""",
    "dikebridge": """
      <path d="M44 250 L356 250"/>
      <path d="M44 222 L356 222"/>
      <path d="M70 222 L70 250 M120 222 L120 250 M170 222 L170 250 M220 222 L220 250 M270 222 L270 250 M320 222 L320 250" class="thin"/>
      <path d="M90 250 L90 300 M150 250 L150 300 M210 250 L210 300 M270 250 L270 300 M330 250 L330 300"/>
      <path d="M50 312 q25 -10 50 0 t50 0 t50 0 t50 0 t50 0 t50 0" class="thin"/>
      <path d="M36 352 Q40 322 34 300 M46 352 Q48 318 56 300 M56 352 Q60 326 70 310 M344 352 Q340 322 346 300 M354 352 Q352 318 344 300 M364 352 Q360 326 352 310" class="thin"/>
      <circle cx="300" cy="120" r="20" class="a"/>""",
    "whalingchurch": """
      <path d="M80 330 L320 330 M92 320 L308 320"/>
      <path d="M100 210 L200 162 L300 210 Z"/>
      <path d="M100 210 L300 210 M100 222 L300 222"/>
      <path d="M116 222 L116 320 M150 222 L150 320 M184 222 L184 320 M216 222 L216 320 M250 222 L250 320 M284 222 L284 320"/>
      <path d="M172 162 L172 100 L228 100 L228 162"/>
      <path d="M182 100 L182 62 L218 62 L218 100 M176 62 L224 62 M200 62 L200 40"/>
      <circle cx="200" cy="128" r="12" class="a"/>""",
    "vhharbor": WAVES + """
      <path d="M110 290 L300 290 L280 318 L130 318 Z"/>
      <path d="M170 290 L170 120 M240 290 L240 104"/>
      <path d="M164 132 L164 280 L118 280 Z M246 116 L246 280 L300 280 Z M176 130 L176 280 L232 280 Z" class="thin"/>
      <path d="M240 104 L264 112 L240 120 Z" class="a"/>
      <path d="M24 280 q8 -14 18 -6 q8 -12 18 -4 q8 -10 18 0 q8 -8 16 4" class="thin"/>""",
})


# ---- fourth set: Vineyard houses and a meeting-house steeple --------------
DRAWINGS.update({
    "capecod": """
      <path d="M40 320 L360 320"/>
      <path d="M92 320 L92 236 L308 236 L308 320"/>
      <path d="M80 242 L140 170 L260 170 L320 242"/>
      <path d="M188 170 L188 144 L212 144 L212 170"/>
      <path d="M188 320 L188 270 L212 270 L212 320 M188 262 L212 262" class="thin"/>
      <rect x="112" y="254" width="28" height="32" class="thin"/><rect x="148" y="254" width="28" height="32" class="thin"/>
      <rect x="224" y="254" width="28" height="32" class="thin"/><rect x="260" y="254" width="28" height="32" class="thin"/>
      <path d="M126 254 L126 286 M112 270 L140 270 M162 254 L162 286 M148 270 L176 270 M238 254 L238 286 M224 270 L252 270 M274 254 L274 286 M260 270 L288 270" class="thin"/>
      <path d="M44 330 L44 300 M60 330 L60 300 M76 330 L76 300 M324 330 L324 300 M340 330 L340 300 M356 330 L356 300 M38 312 L82 312 M318 312 L362 312" class="thin"/>
      <circle cx="170" cy="310" r="7" class="a"/><circle cx="230" cy="310" r="7" class="a"/>""",
    "saltbox": """
      <path d="M40 320 L360 320"/>
      <path d="M78 320 L78 266 M300 320 L300 214"/>
      <path d="M62 276 L204 156 L316 224"/>
      <path d="M190 166 L190 128 L214 128 L214 176"/>
      <rect x="216" y="226" width="26" height="30" class="thin"/><rect x="258" y="232" width="26" height="30" class="thin"/>
      <rect x="216" y="276" width="26" height="30" class="thin"/>
      <path d="M260 320 L260 276 L284 276 L284 320" class="thin"/>
      <rect x="104" y="282" width="26" height="28" class="thin"/><rect x="150" y="272" width="26" height="28" class="thin"/>
      <path d="M229 226 L229 256 M216 241 L242 241 M271 232 L271 262 M258 247 L284 247 M229 276 L229 306 M216 291 L242 291" class="thin"/>
      <path d="M36 320 Q46 304 58 320 M318 320 Q330 302 344 320" class="thin"/>
      <circle cx="320" cy="96" r="18" class="a"/>""",
    "shinglecottage": """
      <path d="M40 320 L360 320"/>
      <path d="M102 320 L102 214 M298 320 L298 214"/>
      <path d="M86 226 L200 124 L314 226"/>
      <path d="M90 264 L310 264 M112 264 L112 320 M288 264 L288 320"/>
      <path d="M128 212 q9 9 18 0 t18 0 t18 0 t18 0 t18 0 t18 0 t18 0 t18 0 M156 188 q9 9 18 0 t18 0 t18 0 t18 0 t18 0" class="thin"/>
      <path d="M186 168 a14 14 0 0 1 28 0 Z M200 154 L200 168" class="thin"/>
      <path d="M186 320 L186 282 L214 282 L214 320" class="thin"/>
      <rect x="132" y="282" width="30" height="26" class="thin"/><rect x="238" y="282" width="30" height="26" class="thin"/>
      <circle cx="74" cy="306" r="9" class="a"/><circle cx="90" cy="296" r="9" class="a"/><circle cx="86" cy="314" r="8" class="a"/>
      <circle cx="326" cy="306" r="9" class="a"/><circle cx="310" cy="296" r="9" class="a"/><circle cx="314" cy="314" r="8" class="a"/>""",
    "church": """
      <path d="M70 326 L330 326"/>
      <path d="M112 326 L112 232 L288 232 L288 326"/>
      <path d="M102 236 L200 182 L298 236"/>
      <path d="M176 200 L176 140 L224 140 L224 200"/>
      <rect x="180" y="110" width="40" height="30" class="thin"/>
      <path d="M190 140 L190 126 q10 -10 20 0 L210 140" class="thin"/>
      <path d="M176 110 L200 38 L224 110 M172 110 L228 110"/>
      <circle cx="200" cy="168" r="10" class="a"/>
      <path d="M184 326 L184 282 Q200 262 216 282 L216 326"/>
      <path d="M134 300 L134 258 Q146 244 158 258 L158 300 Z M242 300 L242 258 Q254 244 266 258 L266 300 Z" class="thin"/>""",
})

HOUSES = ("capecod", "saltbox", "shinglecottage", "cottage")
CHURCH = r"church|meeting.?house|chapel|parish|methodist|baptist|episcopal|congregational|catholic|christian science|ordained|minister|pastor"

# ---- fifth set: school, court, telephone pole, music, sports (Dec 2026) ----
DRAWINGS.update({
    "schoolhouse": """
      <path d="M40 326 L360 326"/>
      <path d="M96 326 L96 214 L304 214 L304 326"/>
      <path d="M80 222 L200 150 L320 222"/>
      <path d="M176 172 L176 108 L224 108 L224 172"/>
      <path d="M172 108 L200 74 L228 108 Z"/>
      <path d="M186 150 Q186 120 200 118 Q214 120 214 150 Z" class="a"/>
      <circle cx="200" cy="154" r="4" class="dot"/>
      <path d="M182 326 L182 262 L218 262 L218 326 M200 262 L200 326" class="thin"/>
      <rect x="116" y="244" width="40" height="44" class="thin"/><rect x="244" y="244" width="40" height="44" class="thin"/>
      <path d="M136 244 L136 288 M116 266 L156 266 M264 244 L264 288 M244 266 L284 266" class="thin"/>
      <rect x="186" y="190" width="28" height="20" class="thin"/>
      <path d="M50 326 L50 290 M66 326 L66 290 M82 326 L82 290 M318 326 L318 290 M334 326 L334 290 M350 326 L350 290 M44 304 L88 304 M312 304 L356 304" class="thin"/>""",
    "courthouse": """
      <path d="M50 330 L350 330 M64 314 L336 314 M78 298 L322 298"/>
      <path d="M78 154 L200 86 L322 154 Z"/>
      <path d="M70 154 L330 154 M84 172 L316 172"/>
      <path d="M106 172 L106 298 M126 172 L126 298 M164 172 L164 298 M184 172 L184 298 M216 172 L216 298 M236 172 L236 298 M274 172 L274 298 M294 172 L294 298" class="thin"/>
      <circle cx="200" cy="128" r="14" class="a"/>
      <path d="M200 40 L200 86 M200 40 L222 48 L200 56" class="thin"/>""",
    "pole": """
      <path d="M40 340 L360 340"/>
      <path d="M200 340 L200 70"/>
      <path d="M128 104 L272 104 M144 146 L256 146"/>
      <path d="M128 104 L128 92 M168 104 L168 92 M232 104 L232 92 M272 104 L272 92 M144 146 L144 134 M256 146 L256 134" class="thin"/>
      <path d="M30 130 Q80 160 128 96 M272 96 Q320 160 370 130 M30 170 Q90 200 144 138 M256 138 Q310 200 370 170" class="thin"/>
      <path d="M200 120 L300 340" class="thin"/>
      <circle cx="96" cy="66" r="22" class="a"/>""",
    "guitar": """
      <path d="M190 64 L210 64 L212 196 L188 196 Z"/>
      <path d="M182 40 L218 40 L216 72 L184 72 Z"/>
      <path d="M176 48 L168 48 M176 62 L168 62 M224 48 L232 48 M224 62 L232 62" class="thin"/>
      <path d="M200 182 C150 182 136 214 156 242 C118 262 116 330 200 340 C284 330 282 262 244 242 C264 214 250 182 200 182 Z"/>
      <circle cx="200" cy="246" r="22" class="a"/>
      <path d="M176 304 L224 304"/>
      <path d="M194 72 L194 304 M206 72 L206 304" class="thin"/>
      <path d="M100 110 L100 170 q-12 -10 -24 2 q0 16 24 4 M100 110 L120 126 M310 150 L310 214 q-12 -10 -24 2 q0 16 24 4 M310 150 L336 142 L336 204 q-12 -10 -24 2 q0 16 24 4" class="thin"/>""",
    "trophy": """
      <path d="M130 80 L270 80 L262 160 Q254 214 200 222 Q146 214 138 160 Z"/>
      <path d="M134 104 Q80 104 92 148 Q102 180 142 178 M266 104 Q320 104 308 148 Q298 180 258 178"/>
      <path d="M200 222 L200 262 M172 262 L228 262 L236 290 L164 290 Z"/>
      <path d="M140 290 L260 290 L260 330 L140 330 Z"/>
      <path d="M166 310 L234 310" class="thin"/>
      <path d="M200 112 L209 134 L232 135 L214 149 L221 171 L200 158 L179 171 L186 149 L168 135 L191 134 Z" class="a"/>""",
})

# ---- sixth set: rescues, wrecks and local landmarks (Dec 2026) -------------
# Drawn from references: Shenandoah's raked masts, square topsail and topgallant (Gazette, Jul 1964);
# the 1895 Marine Hospital's front gable, stepped wings, porch and four chimneys (National Register form);
# Fran Forman's 1977 flag, a white gull on a red-orange sun; the Oak Bluffs soldier, hands on his rifle barrel.
DRAWINGS.update({
    "shipwreck": """
      <path d="M70 226 Q190 250 322 218 L300 284 L104 284 Q80 260 70 226 Z" transform="rotate(-13 200 250)"/>
      <path d="M84 246 Q190 266 312 238" class="thin" transform="rotate(-13 200 250)"/>
      <path d="M322 218 L378 198" transform="rotate(-13 200 250)"/>
      <path d="M146 236 L146 76 M238 234 L238 150" transform="rotate(-13 200 250)"/>
      <path d="M238 150 L262 172 L300 128" transform="rotate(-13 200 250)"/>
      <path d="M146 96 L84 118 L78 214 L146 222" class="thin" transform="rotate(-13 200 250)"/>
      <path d="M100 150 l16 12 l-10 14 l18 12" class="thin" transform="rotate(-13 200 250)"/>
      <path d="M146 78 L322 218" class="thin" transform="rotate(-13 200 250)"/>
      <path d="M36 338 Q44 300 78 304 Q92 278 128 290 Q150 300 156 326 M232 332 Q236 286 276 284 Q300 262 330 280 Q362 292 366 338" />
      <path d="M96 304 q10 8 8 22 M292 292 q-8 12 0 26" class="thin"/>
      <path d="M156 326 q36 -34 76 0"/>
      <path d="M40 356 q20 -12 40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0"/>
      <circle cx="318" cy="66" r="22" class="a"/>""",
    "surfboat": """
      <path d="M62 226 Q86 262 118 284 L282 250 Q312 222 326 182 Q196 238 62 226 Z"/>
      <path d="M92 250 Q206 252 312 212" class="thin"/>
      <circle cx="136" cy="184" r="13"/><circle cx="188" cy="176" r="13"/><circle cx="240" cy="160" r="13"/>
      <path d="M120 228 Q122 200 138 198 Q152 200 156 224 M172 222 Q174 192 190 190 Q206 192 208 214 M224 210 Q226 176 242 174 Q258 176 260 200"/>
      <path d="M150 210 L104 316 M202 204 L170 312 M254 190 L238 300" class="thin"/>
      <path d="M284 194 L284 122"/>
      <path d="M270 122 L298 122 L294 92 L274 92 Z" class="a"/>
      <path d="M30 312 Q80 344 134 304 Q184 270 226 306 Q268 338 312 290 Q342 258 372 276"/>
      <path d="M40 344 q20 -12 40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0 t40 0" class="thin"/>""",
    "cutter": WAVES + """
      <path d="M30 238 Q120 254 364 254 L356 322 L84 322 Q50 290 30 238 Z"/>
      <path d="M96 250 L128 322 L156 322 L126 252 Z" class="a"/>
      <path d="M140 253 L170 322" class="thin"/>
      <path d="M140 252 L140 212 L284 212 L284 254 M156 212 L166 168 L228 168 L234 212"/>
      <path d="M172 188 h12 M194 188 h12 M214 188 h8 M162 232 h12 M192 232 h12 M222 232 h12 M252 232 h12" class="thin"/>
      <path d="M246 212 L250 172 L274 172 L278 212"/>
      <path d="M200 168 L200 82 M178 112 L222 112 M186 134 L214 134"/>
      <path d="M200 82 L356 252 M200 82 L36 236" class="thin"/>
      <path d="M96 246 L96 226 L116 226 L116 248 M96 232 L70 224" class="thin"/>
      <path d="M306 254 L306 230 L344 230" class="thin"/>""",
    "shenandoah": WAVES + """
      <path d="M44 268 Q180 304 318 262 L296 314 Q200 326 84 314 Q58 296 44 268 Z" class="dot"/>
      <path d="M318 262 L390 230"/>
      <path d="M218 284 L188 60 M136 286 L108 72"/>
      <path d="M128 262 L114 164 L56 142 L26 256 Z"/>
      <path d="M210 262 L198 178 L154 162 L142 262 Z"/>
      <path d="M112 150 L104 88 L66 130 Z" class="thin"/>
      <path d="M160 84 L232 76 M150 124 L250 113 M146 170 L262 157"/>
      <path d="M162 84 Q168 104 154 123 M230 76 Q246 94 246 113 M154 124 Q164 146 150 169 M246 114 Q264 134 258 157" class="thin"/>
      <path d="M218 176 L238 262 L312 254 Z M262 178 L326 250 L378 232 Z" class="thin"/>
      <path d="M108 72 L78 62 L104 52 Z" class="a"/>""",
    "library": """
      <path d="M50 330 L350 330 M150 316 L250 316"/>
      <path d="M76 330 L76 190 L324 190 L324 330"/>
      <path d="M62 190 L112 128 L288 128 L338 190 Z"/>
      <path d="M146 190 L200 146 L254 190 Z"/>
      <path d="M158 190 L158 316 M242 190 L242 316"/>
      <path d="M176 316 L176 242 Q200 216 224 242 L224 316 M200 230 L200 316" class="thin"/>
      <path d="M92 222 L140 222 L140 290 L92 290 Z M116 222 L116 290 M92 246 L140 246 M260 222 L308 222 L308 290 L260 290 Z M284 222 L284 290 M260 246 L308 246" class="thin"/>
      <path d="M200 78 Q172 62 144 72 L144 112 Q172 102 200 116 Q228 102 256 112 L256 72 Q228 62 200 78 Z" class="a"/>
      <path d="M200 78 L200 116" class="thin"/>""",
    "easel": """
      <path d="M200 60 L200 92 M146 270 L112 344 M254 270 L288 344 M200 270 L200 330"/>
      <path d="M84 270 L316 270"/>
      <rect x="92" y="92" width="216" height="178"/>
      <path d="M92 222 Q130 214 160 192 Q196 166 232 166 L258 178 L270 206 L308 212" class="thin"/>
      <path d="M212 166 L215 138 L229 138 L232 166 M211 138 L222 126 L233 138" class="thin"/>
      <path d="M92 240 q18 -8 36 0 t36 0 t36 0 t36 0 t36 0 t36 0" class="thin"/>
      <circle cx="136" cy="134" r="17" class="a"/>
      <path d="M322 250 L356 176 M322 250 L312 266" class="thin"/>""",
    "mvmuseum": """
      <path d="M30 326 L370 326"/>
      <path d="M46 326 L46 226 L112 226 M354 326 L354 226 L288 226"/>
      <path d="M34 226 L62 190 L112 190 M366 226 L338 190 L288 190"/>
      <path d="M112 326 L112 176 M288 326 L288 176"/>
      <path d="M96 178 L200 104 L304 178 Z"/>
      <path d="M126 156 L126 96 L146 96 L146 142 M274 156 L274 96 L254 96 L254 142 M160 132 L160 90 L176 90 L176 120 M240 132 L240 90 L224 90 L224 120" class="thin"/>
      <path d="M184 166 L184 146 Q200 128 216 146 L216 166 Z" class="a"/>
      <path d="M136 196 h22 v32 h-22 Z M189 196 h22 v32 h-22 Z M242 196 h22 v32 h-22 Z" class="thin"/>
      <path d="M124 250 L276 250 M124 240 L276 240 M130 250 L130 312 M166 250 L166 312 M234 250 L234 312 M270 250 L270 312 M124 312 L276 312"/>
      <path d="M186 312 L186 268 L214 268 L214 312 M130 290 L166 290 M234 290 L270 290 M142 290 L142 312 M154 290 L154 312 M246 290 L246 312 M258 290 L258 312" class="thin"/>
      <path d="M46 276 L112 276 M288 276 L354 276 M68 226 L68 326 M90 226 L90 326 M310 226 L310 326 M332 226 L332 326" class="thin"/>""",
    "townhall": """
      <path d="M50 330 L350 330"/>
      <path d="M96 330 L96 196 L304 196 L304 330"/>
      <path d="M82 196 L200 134 L318 196 Z"/>
      <path d="M168 150 L168 98 L232 98 L232 150"/>
      <path d="M160 98 L240 98 M176 98 Q178 66 200 64 Q222 66 224 98"/>
      <path d="M200 64 L200 28 M200 30 L226 37 L200 45" class="thin"/>
      <circle cx="200" cy="121" r="13" class="a"/>
      <path d="M200 113 L200 121 L206 124" class="thin"/>
      <path d="M176 330 L176 266 L224 266 L224 330 M200 266 L200 330 M166 266 L200 248 L234 266" class="thin"/>
      <path d="M116 220 h32 v40 h-32 Z M116 240 h32 M132 220 v40 M252 220 h32 v40 h-32 Z M252 240 h32 M268 220 v40 M116 282 h32 v32 h-32 Z M252 282 h32 v32 h-32 Z" class="thin"/>
      <path d="M178 172 L222 172" class="thin"/>""",
    "secessionflag": """
      <path d="M66 356 L66 48 M42 356 L90 356"/>
      <path d="M66 66 Q136 40 202 66 T350 66 L350 258 Q270 284 202 258 T66 258"/>
      <circle cx="210" cy="162" r="72" class="a"/>
      <path d="M150 238 Q176 218 188 190 Q150 176 126 134 Q168 156 200 158 Q208 116 262 82 Q250 130 230 160 Q246 158 258 148 L276 150 L262 162 Q246 186 214 196 Q190 226 150 238 Z" class="gull"/>""",
    "soldier": """
      <path d="M96 356 L304 356 M116 356 L124 326 L276 326 L284 356"/>
      <path d="M142 326 L150 290 L250 290 L258 326 M132 290 L268 290"/>
      <path d="M176 304 q24 26 48 0 Z" class="a"/>
      <path d="M172 62 L178 34 Q202 26 226 36 L230 62 Z M164 66 Q200 50 238 66"/>
      <path d="M176 68 Q174 104 201 106 Q228 104 226 68"/>
      <path d="M186 90 q8 -8 15 0 q7 -8 15 0" class="thin"/>
      <path d="M182 102 Q138 110 124 184 Q152 196 182 186 M220 102 Q264 110 278 184 Q250 196 220 186"/>
      <path d="M188 106 L201 118 L214 106 M150 192 L144 242 Q200 252 258 242 L252 192"/>
      <path d="M170 246 L168 284 L154 288 M232 246 L234 284 L248 288"/>
      <path d="M194 176 L192 288 L210 288 L208 176" class="thin"/>
      <path d="M182 160 Q201 148 220 160 L218 180 Q201 188 184 180 Z"/>""",
})

# Stories whose generic icon (a flag, a scroll, a book...) gives way to the place itself.
GENERIC = {"scroll", "book", "cottage", "flag", "compass", "flame", "island", "anchor", "newspaper",
           "ship", "thermometer", "storm", "snow", "lighthouse"}
PLACES = [  # (pattern, drawing, icons it may replace — None means any generic one)
    (r"menemsha", "menemsha", None),
    (r"dy?ke bridge|poucha", "dikebridge", None),
    (r"great plains?|katama plain|state forest", "greatplain", {"flame", "scroll", "book", "flag", "compass", "island"}),
    (r"campground|camp.?meeting|wesleyan grove|cottage city", "campground",
     {"scroll", "book", "cottage", "flag", "compass", "island", "newspaper"}),
    (r"mill pond|grist ?mill", "millpond", None),
    (r"gay head|aquinnah", "gayhead", None),
    (r"edgartown (harbor )?light|lighthouse beach", "edgartownlight", None),
    (r"whaling church", "whalingchurch", None),
    (r"froze|frozen|\bice\b|iced in|ice-?bound", "iceharbor", {"thermometer", "snow", "ship", "anchor", "scroll", "book", "flag", "compass", "island"}),
    (r"holmes.? hole|vineyard haven harbor|schooner", "vhharbor", {"ship", "anchor", "scroll", "book", "flag", "compass", "island", "newspaper"}),
]


def place_for(text: str, art: str, town: str = "") -> str:
    """Swap a generic icon for a drawing of the place the story happened, when the text names one."""
    import re as _re
    import zlib
    if art == "newspaper" and _re.search(r"gazette|star was printed", text, _re.I):
        return art         # a story about the paper itself keeps the paper
    if art == "flag" and _re.search(r"parade|armistice", text, _re.I):
        return art
    if art == "cliffs":
        return "gayhead"   # one drawing of the cliffs, the newer one
    if art == "umbrella" and _re.search(r"degrees|inches|wettest|coldest|warmest|hottest", text, _re.I):
        # weather records: a beach umbrella only for a hot beach-season day
        if _re.search(r"inches of rain|wettest", text, _re.I):
            return "rain"
        if _re.search(r"coldest|fell to|never fell below|never got above", text, _re.I):
            return "thermometer"
        if _re.search(r"january|february|march|april|october|november|december", text, _re.I):
            return "sun"
        return "umbrella"
    if art in ("cottage", "tabernacle") and _re.search(CHURCH, text, _re.I) \
            and not _re.search(r"campground|camp.?meeting|tabernacle|wesleyan", text, _re.I):
        return "church"
    if art == "cottage" and not any(_re.search(p, text, _re.I) for p, *_ in PLACES):
        return HOUSES[zlib.crc32(text.encode()) % len(HOUSES)]   # a mix of Vineyard houses, steady per story
    if art not in GENERIC:
        return art
    for pat, name, allowed in PLACES:
        if _re.search(pat, text, _re.I) and (allowed is None or art in allowed):
            # a lighthouse story stays a lighthouse unless it is one we draw
            if art == "lighthouse" and name not in ("gayhead", "edgartownlight"):
                continue
            return name
    # otherwise an abstract icon becomes the town's landmark
    if art in TOWN_ICONS_REPLACE and town in TOWN_SCENES:
        pick = TOWN_SCENES[town]
        if isinstance(pick, tuple):   # towns with two landmarks alternate, steadily per story
            pick = pick[zlib.crc32(text.encode()) % len(pick)]
        return pick
    return art


TOWN_ICONS_REPLACE = {"scroll", "book", "compass", "newspaper", "flag"}
TOWN_SCENES = {"Edgartown": ("edgartownlight", "whalingchurch"), "Oak Bluffs": "campground", "Tisbury": "vhharbor",
               "West Tisbury": "millpond", "Chilmark": "menemsha", "Aquinnah": "gayhead",
               "Chappaquiddick": "chappyferry"}


_STYLE = """<style>
  path, rect, circle, ellipse {{ fill: none; stroke: {navy}; stroke-width: 7; stroke-linecap: round; stroke-linejoin: round; }}
  .thin {{ stroke-width: 4; }}
  .bold {{ stroke-width: 12; }}
  .a {{ fill: {accent}; stroke: {navy}; stroke-width: 5; }}
  .dot {{ fill: {navy}; }}
  .island {{ fill: {fill}; }}
  .gull {{ fill: #FFFFFF; }}
  .accentline {{ stroke: {accent}; stroke-width: 12; }}
</style>"""


def svg(name: str, navy: str = C.NAVY, accent: str = C.ACCENT, fill: str = "none") -> str:
    body = DRAWINGS.get(name, DRAWINGS["island"])
    if "{island}" in body:
        body = body.replace("{island}", _island_path())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">'
            f'{_STYLE.format(navy=navy, accent=accent, fill=fill)}{body}</svg>')


@lru_cache(maxsize=64)
def image(name: str, size: int, navy: str = C.NAVY, accent: str = C.ACCENT, fill: str = "none",
          sketch: int | None = None) -> Image.Image:
    """The finished drawing. With a sketch seed it comes out in a looser, pen-on-paper hand."""
    if sketch is not None:
        im = _sketch_png(svg(name, navy, accent, fill), size, sketch)
        if im is not None:
            return im
    import cairosvg
    png = cairosvg.svg2png(bytestring=svg(name, navy, accent, fill).encode(), output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


# ---- the hand-drawn look: a wobbly line, a faint second pass, ink grain ----

def _sketchify(svg_text: str, seed: int) -> str:
    """Wrap a drawing's body so the line wavers like a pen, with a lighter second stroke beside it."""
    head, rest = svg_text.split("</style>", 1)
    body = rest.rsplit("</svg>", 1)[0]

    def filt(i: int, s: int, scale: float) -> str:
        return (f'<filter id="w{i}" x="-10%" y="-10%" width="120%" height="120%">'
                f'<feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves="2" seed="{s}" result="n"/>'
                f'<feDisplacementMap in="SourceGraphic" in2="n" scale="{scale}" xChannelSelector="R" '
                f'yChannelSelector="G" result="d"/>'
                f'<feTurbulence type="fractalNoise" baseFrequency="0.35" numOctaves="1" seed="{s + 7}" result="m"/>'
                f'<feDisplacementMap in="d" in2="m" scale="2.2" xChannelSelector="R" yChannelSelector="G"/></filter>')
    ghost = ".ghost path, .ghost rect, .ghost circle, .ghost ellipse { stroke-width:2.2; fill:none; opacity:.5; }"
    head = head.replace("stroke-width: 7;", "stroke-width: 6.5;").replace(".thin { stroke-width: 4; }", "")
    return (f'{head} .thin {{ stroke-width: 3.6; }} {ghost}</style>'
            f'<defs>{filt(1, seed, 7)}{filt(2, seed + 31, 9)}</defs>'
            f'<g filter="url(#w1)">{body}</g>'
            f'<g class="ghost" filter="url(#w2)" transform="translate(1.6,1.2)">{body}</g></svg>')


def _sketch_png(svg_text: str, size: int, seed: int) -> Image.Image | None:
    """Render with librsvg (cairosvg skips SVG filters) and add ink grain; None if rsvg isn't installed."""
    import shutil
    import subprocess
    if not shutil.which("rsvg-convert"):
        return None
    png = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size)],
                         input=_sketchify(svg_text, seed).encode(), capture_output=True, check=True).stdout
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    import numpy as np
    a = np.asarray(im).copy()
    a[..., 3] = (a[..., 3] * _grain(size, seed)).astype("uint8")
    return Image.fromarray(a)


@lru_cache(maxsize=4)
def _grain(size: int, seed: int):
    """Fixed per drawing, so an animated sketch doesn't shimmer frame to frame."""
    import numpy as np
    rng = np.random.default_rng(seed)
    fine = rng.uniform(0.72, 1.0, (size, size))
    k = size // 24 + 1
    blot = np.asarray(Image.fromarray(rng.uniform(0, 255, (k, k)).astype("uint8")).resize((size, size), Image.BICUBIC))
    return fine * (0.82 + 0.18 * blot / 255.0)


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
        if {"a", "dot", "island", "gull"} & set(classes):
            style += f"fill-opacity:{fill_p:.3f};"
        a["style"] = style
        attr = " ".join(f"{k}={quoteattr(v)}" for k, v in a.items())
        parts.append(f"<{tag} {attr}/>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">'
            f'{_STYLE.format(navy=navy, accent=accent, fill=fill)}{"".join(parts)}</svg>')


def image_progress(name: str, p: float, size: int, navy: str = C.NAVY, accent: str = C.ACCENT,
                   fill: str = "none", sketch: int | None = None) -> Image.Image:
    import cairosvg
    if p >= 1:
        return image(name, size, navy, accent, fill, sketch)
    if sketch is not None:
        im = _sketch_png(svg_progress(name, p, navy, accent, fill), size, sketch)
        if im is not None:
            return im
    png = cairosvg.svg2png(bytestring=svg_progress(name, p, navy, accent, fill).encode(),
                           output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")
