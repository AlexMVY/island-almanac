"""Build the Island Almanac wall calendar as a 26-page print PDF for Prodigi.

Prodigi's undated A4 calendar (CALENDAR-A4-L-UNDATED) takes one PDF of 26 landscape A4 pages:
page 1 front cover, even pages 2-24 the picture page for each month (it hangs above the wire),
odd pages 3-25 that month's grid, page 26 the back cover, printed upside down. No bleed or crop
marks; backgrounds run to the edge.

    python tools/calendar_pdf.py --start 2027-01 --out calendar.pdf [--dates dates.txt] [--png DIR]

--dates is a file with the buyer's own days ("1/16 Mom's birthday; 7/4 Anniversary"). It is
read, drawn into the grid and never printed to the log: the repo is public.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from islandmorning import art  # noqa: E402
from islandmorning.almanac_data.calendar_hooks import HOOKS  # noqa: E402

PLAN = json.loads((ROOT / "islandmorning/almanac_data/calendar_plan.json").read_text())
FONTS = (ROOT / "islandmorning/fonts").as_uri()
MONTHS = list(calendar.month_name)[1:]
NAVY, SAND, GOLD, SOFT, LINE = "#042C53", "#FAEEDA", "#B7862B", "#4F6077", "#E3D2B6"
e = html.escape


def mix(a: str, b: str, t: float) -> str:
    """Solid colour between a and b (no transparency in the print file)."""
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(pa, pb))


def drawing(name: str, ink: str) -> str:
    return art.svg(name, navy=ink)


def parse_dates(text: str) -> dict[str, list[str]]:
    """'1/16 Mom's birthday; 7/4 Anniversary' -> {'01-16': ["Mom's birthday"], ...}"""
    out: dict[str, list[str]] = {}
    text = text.replace("’", "'")
    for m, d, label in re.findall(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[:\-–]?\s*([^;\n,]*)", text)[:24]:
        m, d = int(m), int(d)
        if not (1 <= m <= 12 and 1 <= d <= 31) or d > calendar.monthrange(2028, m)[1]:
            continue
        label = re.sub(r"[<>{}]", "", label).strip()[:24] or "★"
        out.setdefault(f"{m:02d}-{d:02d}", []).append(label)
    return out


CSS = f"""
@font-face{{font-family:Lora;src:url({FONTS}/Lora-Variable.ttf)}}
@font-face{{font-family:Lora;font-style:italic;src:url({FONTS}/Lora-Italic-Variable.ttf)}}
@font-face{{font-family:Inter;font-weight:400;src:url({FONTS}/Inter-Regular.otf)}}
@font-face{{font-family:Inter;font-weight:500;src:url({FONTS}/Inter-Medium.otf)}}
@font-face{{font-family:Inter;font-weight:600;src:url({FONTS}/Inter-SemiBold.otf)}}
@page{{size:297mm 210mm;margin:0}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0}}
.pg{{width:297mm;height:210mm;overflow:hidden;position:relative;page-break-after:always;break-after:page}}
.pg:last-child{{page-break-after:auto;break-after:auto}}
.in{{position:absolute;inset:0;display:flex;flex-direction:column}}
svg{{display:block}}
.s svg{{width:100%;height:100%}}
.brand{{font:600 19px Lora}} .brand small{{display:block;font:600 10.5px Inter;letter-spacing:.2em}}
.caps{{font:600 12.5px Inter;letter-spacing:.2em;text-transform:uppercase}}

/* cover */
.cover{{background:{SAND};color:{NAVY}}}
.cover .in{{padding:22mm 16mm 13mm 18mm;flex-direction:row;gap:12mm}}
.cover .l{{flex:0 0 108mm;display:flex;flex-direction:column}}
.cover .hd{{display:flex;align-items:center;gap:14px}} .cover .hd .s{{width:58px;height:58px}}
.cover .hd b{{font:600 27px Lora;display:block}} .cover .hd small{{display:block;font:600 11px Inter;letter-spacing:.22em;color:{GOLD}}}
.cover h1{{font:500 50px/1.06 Lora;margin:13mm 0 4mm}}
.cover .sub{{font:italic 400 19px/1.35 Lora;color:{SOFT}}}
.cover .yr{{margin-top:auto;font:500 64px/1 Lora}}
.cover .ft{{font:500 13px Inter;color:{SOFT};margin-top:4mm}}
.cover .m{{flex:1;display:grid;grid-template-columns:repeat(4,1fr);grid-template-rows:repeat(3,1fr);gap:9px;align-self:stretch}}
.cover .t{{border-radius:9px;position:relative;padding:22px 10px 6px;display:flex;align-items:center;justify-content:center}}
.cover .t svg{{width:88%;height:auto;max-height:100%}}
.cover .t span{{position:absolute;left:11px;top:9px;font:600 11px Inter;letter-spacing:.18em}}

/* month picture page: hangs above the wire, so the bottom edge is the bound edge */
.top .in{{padding:12mm 16mm 22mm}}
.top .row{{flex:1;display:grid;grid-template-columns:86mm 1fr;gap:12mm;align-items:center}}
.top .row svg{{width:100%;height:auto}}
.top .subj{{position:absolute;right:16mm;top:13mm}}
.top .yr{{font:500 84px/1 Lora;margin:5px 0 12px}}
.top .story{{font:400 24px/1.36 Lora}}
.top .mt{{margin:0 0 3mm}}
.top .more{{display:grid;grid-template-columns:repeat(3,1fr);gap:8mm;border-top:1.5px solid currentColor;padding-top:4mm}}
.top .mo{{font:400 13.5px/1.45 Lora}} .top .mo .dt{{font:600 10.5px Inter;letter-spacing:.14em;text-transform:uppercase;margin-bottom:3px}}

/* month grid: the wire is along the top edge */
.grid .in{{padding:19mm 13mm 9mm}}
.grid .mh{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:9px}}
.grid h2{{font:500 50px/1 Lora;margin:0}}
.grid .dow,.grid .g{{display:grid;grid-template-columns:repeat(7,1fr)}}
.grid .dow div{{font:600 11px Inter;letter-spacing:.18em;text-transform:uppercase;padding:0 8px 6px}}
.grid .g{{flex:1;border-top:2px solid currentColor}}
.grid .c{{padding:6px 8px 6px;display:flex;flex-direction:column;overflow:hidden}}
.grid .c b{{font:500 21px/1 Lora}}
.grid .c .you{{font:italic 500 11.5px/1.2 Lora;color:#A8432A;margin-top:3px}}
.grid .c .yr{{margin-top:auto;font:600 10.5px Inter;letter-spacing:.04em}}
.grid .c .h{{font:400 11.5px/1.22 Inter;max-height:2.5em;overflow:hidden}}
.grid .ft{{display:flex;justify-content:space-between;margin-top:6px;font:500 11px Inter}}

/* back cover: page 26 is printed upside down */
.back{{background:{SAND};color:{NAVY}}}
.back .in{{padding:20mm 16mm 12mm;transform:rotate(180deg)}}
.back h2{{font:500 40px Lora;margin:3px 0 5mm}}
.back .k{{color:{GOLD}}}
.back .tw{{display:grid;grid-template-columns:repeat(2,1fr);column-gap:11mm;flex:1;align-content:start}}
.back .t{{display:grid;grid-template-columns:76px 1fr;gap:16px;align-items:start;padding:13px 0 15px;border-top:1px solid {LINE}}}
.back .t svg{{width:76px;height:76px}}
.back .nm{{font:600 21px Lora}} .back .dt{{font:600 10px Inter;letter-spacing:.14em;color:{GOLD};text-transform:uppercase;margin:2px 0 3px}}
.back .st{{font:400 15px/1.45 Lora;color:#23384F}}
.back .ft{{display:flex;justify-content:space-between;align-items:center;font:500 12px Inter;color:{SOFT};border-top:1px solid {LINE};padding-top:8px}}
.back .ft .s{{width:40px;height:40px}}
"""


def months_from(start: dt.date) -> list[tuple[int, int]]:
    y, m = start.year, start.month
    out = []
    for _ in range(12):
        out.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def cover(seq, label):
    tiles = "".join(
        f'<div class="t" style="background:{p["bg"]};color:{p["fg"]};{"box-shadow:inset 0 0 0 1px " + LINE if p["bg"] == SAND else ""}">'
        f'<span>{MONTHS[m - 1][:3].upper()}</span>{drawing(p["art"], p["fg"])}</div>'
        for (y, m), p in ((ym, PLAN["months"][ym[1] - 1]) for ym in seq))
    return (f'<div class="pg cover"><div class="in"><div class="l">'
            f'<div class="hd"><div class="s">{art.seal_svg(ring=False)}</div><div><b>Island Almanac</b><small>MARTHA\'S VINEYARD</small></div></div>'
            f'<h1>A Year on<br>Martha\'s Vineyard</h1><div class="sub">A true island story for every day of the year</div>'
            f'<div class="yr">{e(label)}</div><div class="ft">Twelve months, twelve island stories, and one for every day</div>'
            f'</div><div class="m">{tiles}</div></div></div>')


def top_page(m: int):
    p = PLAN["months"][m - 1]
    more = "".join(f'<div class="mo"><div class="dt" style="color:{p["soft"]}">{e(d)}</div><div>{e(t)}</div></div>' for d, t in p["more"])
    return (f'<div class="pg top" style="background:{p["bg"]};color:{p["fg"]}"><div class="in">'
            f'<div class="brand">Island Almanac<small style="color:{p["soft"]}">MARTHA\'S VINEYARD</small></div>'
            f'<div class="subj caps" style="color:{p["soft"]}">{MONTHS[m - 1]} · {e(p["subject"])}</div>'
            f'<div class="row"><div>{drawing(p["art"], p["fg"])}</div><div>'
            f'<div class="caps" style="color:{p["soft"]}">{e(p["date"])}</div><div class="yr">{e(p["year"])}</div>'
            f'<div class="story">{e(p["story"])}</div></div></div>'
            f'<div class="mt caps" style="color:{p["soft"]};font-size:11px">More from the almanac · {e(p["subject"])}</div>'
            f'<div class="more">{more}</div></div></div>')


def grid_page(y: int, m: int, mine: dict[str, list[str]]):
    p = PLAN["months"][m - 1]
    fg, bg, soft = p["fg"], p["bg"], p["soft"]
    rule = mix(bg, fg, .22)
    first = (dt.date(y, m, 1).weekday() + 1) % 7          # Sunday first
    n = calendar.monthrange(y, m)[1]
    rows = -(-(first + n) // 7)
    cells = []
    for i in range(rows * 7):
        d = i - first + 1
        style = f"border-right:1px solid {rule};border-bottom:1px solid {rule}"
        if not 1 <= d <= n:
            cells.append(f'<div class="c" style="{style};background:{mix(bg, "#FFFFFF", .45)}"></div>')
            continue
        key = f"{m:02d}-{d:02d}"
        yr, hook = HOOKS.get(key, ("", ""))
        you = "".join(f'<span class="you">★ {e(x)}</span>' for x in mine.get(key, []))
        if you:
            style += f";background:{mix(bg, '#FFF4DE', .75)}"
        cells.append(f'<div class="c" style="{style}"><b>{d}</b>{you}'
                     f'<span class="yr" style="color:{soft}">{e(yr)}</span><span class="h">{e(hook)}</span></div>')
    dow = "".join(f'<div style="color:{soft}">{x}</div>' for x in ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"))
    return (f'<div class="pg grid" style="background:{bg};color:{fg}"><div class="in">'
            f'<div class="mh"><h2>{MONTHS[m - 1]} {y}</h2><span class="caps" style="color:{soft}">A story for every day</span></div>'
            f'<div class="dow">{dow}</div>'
            f'<div class="g" style="grid-template-rows:repeat({rows},1fr);border-left:1px solid {rule}">{"".join(cells)}</div>'
            f'<div class="ft" style="color:{soft}"><span>Full stories: islandalmanac.com/on-this-day</span><span>@island_almanac</span></div>'
            f'</div></div>')


def back():
    towns = "".join(f'<div class="t">{drawing(a, NAVY)}<div><div class="nm">{e(n)}</div><div class="dt">{e(d)}</div>'
                    f'<div class="st">{e(s)}</div></div></div>' for n, a, d, s in PLAN["towns"])
    return (f'<div class="pg back"><div class="in"><div class="k caps">The island in this calendar</div>'
            f'<h2>Six towns and an island</h2><div class="tw">{towns}</div>'
            f'<div class="ft"><span>Every story, with its source: islandalmanac.com</span>'
            f'<div class="s">{art.seal_svg(ring=False)}</div><span>@island_almanac</span></div></div></div>')


def build_html(start: dt.date, mine: dict[str, list[str]]) -> str:
    seq = months_from(start)
    label = str(start.year) if start.month == 1 else f"{MONTHS[seq[0][1] - 1][:3]} {seq[0][0]} – {MONTHS[seq[-1][1] - 1][:3]} {seq[-1][0]}"
    pages = [cover(seq, label)]
    for y, m in seq:
        pages += [top_page(m), grid_page(y, m, mine)]
    pages.append(back())
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(pages)}</body></html>'


def render(doc: str, out: Path, png_dir: Path | None = None) -> int:
    from playwright.sync_api import sync_playwright
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".html")
    tmp.write_text(doc)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        pg.goto(tmp.as_uri())
        pg.wait_for_timeout(500)
        pg.pdf(path=str(out), width="297mm", height="210mm", print_background=True, prefer_css_page_size=True)
        if png_dir:
            png_dir.mkdir(parents=True, exist_ok=True)
            pg.set_viewport_size({"width": 1123, "height": 794})
            for i, el in enumerate(pg.query_selector_all(".pg"), 1):
                el.screenshot(path=str(png_dir / f"page{i:02d}.png"))
        b.close()
    tmp.unlink()
    from pypdf import PdfReader
    return len(PdfReader(str(out)).pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default=f"{dt.date.today().year + 1}-01", help="first month, YYYY-MM")
    ap.add_argument("--dates", help="file with the buyer's own days")
    ap.add_argument("--out", default="calendar.pdf")
    ap.add_argument("--png", help="also save each page as a PNG in this folder")
    a = ap.parse_args()
    y, m = map(int, a.start.split("-"))
    mine = parse_dates(Path(a.dates).read_text()) if a.dates else {}
    n = render(build_html(dt.date(y, m, 1), mine), Path(a.out), Path(a.png) if a.png else None)
    print(f"calendar: {n} pages, starting {MONTHS[m - 1]} {y}, {sum(map(len, mine.values()))} personal dates")
    if n != 26:
        sys.exit(f"expected 26 pages, got {n}")


if __name__ == "__main__":
    main()
