"""Island Almanac weekly carousel: "This week in Martha's Vineyard history".

Posted Sunday mornings. Slides: a cover listing the week, the seven daily cards
(Monday through Sunday), and, when one of the week's stories has a matching
public-domain photo in the image bank, a "From the archives" slide.
"""
import datetime as dt
import json
import re
from pathlib import Path

import requests

from . import almanac, render
from .almanac_data.calendar_hooks import HOOKS
from .almanac_data.recap_hooks import RECAP_HOOKS
from .render import Canvas, font, hexrgb, mix, wrap, fit_font, label, almanac_theme, SS

ARCHIVE_RAW = "https://raw.githubusercontent.com/AlexMVY/island-almanac/archive/archive/"
APPROVED = Path(__file__).resolve().parent.parent / "archive" / "approved.json"

# image-bank tag -> words in a story that make that photo a good match
ARCHIVE_MATCH = [   # most specific first; a story only gets a photo of its own subject
    ("nancy-luce", r"Nancy Luce"), ("grant-1874", r"\bGrant\b"),
    ("illumination", r"Illumination"), ("camp-meeting", r"camp meeting|canvas tabernacle"),
    ("tabernacle", r"Tabernacle"), ("gingerbread", r"gingerbread|Campground"),
    ("gay-head-light", r"Gay Head Light|Gay Head's|lighthouse at Gay Head|Skiff"),
    ("gay-head-cliffs", r"Gay Head Cliffs|clay cliffs"), ("menemsha", r"Menemsha"),
    ("holmes-hole", r"Holmes Hole"), ("railroad", r"railroad|Mattakeset"),
    ("steamer", r"steamer|steamship|Steamship Authority|Island Home"),
    ("airport", r"\bairport\b|air station"), ("lake-anthony", r"Oak Bluffs Harbor|Squash Meadow"),
    ("ocean-park", r"Ocean Park"), ("edgartown-light", r"Edgartown Harbor Light"),
    ("cottage-city", r"Cottage City"), ("cape-poge", r"Cape Poge"), ("squibnocket", r"Squibnocket"),
]


def week_days(today: dt.date) -> list[dt.date]:
    monday = today - dt.timedelta(days=today.weekday())
    return [monday + dt.timedelta(days=i) for i in range(7)]


def short_label(e: dict) -> str:
    if e["kind"] == "dated":
        return f"{e['year']}"
    if e["kind"] == "weather":
        return "Weather"
    return e["town"].replace("Island-wide", "Vineyard")


_LEAD_DATE = re.compile(r"^(?:(?:In|On|By|From|At|During|Early|Late)\b[^,.]{0,40}?\b(?:1[5-9]\d\d|20\d\d)\b,?|From this date on,)\s*")


def headline(e: dict, limit: int = 115) -> str:
    """A short, complete line for the caption (and a cover day with no short line): no mid-sentence cut-offs.

    Dated stories drop a leading "In March 1959" (the year is already shown), then
    the first sentence is kept; if that's still long, it ends at a natural break."""
    t = e["text"].strip()
    if e["kind"] == "dated":
        t2 = _LEAD_DATE.sub("", t)
        if t2 != t and t2:
            t = t2[0].upper() + t2[1:]
    abbrev = ("Sen", "Gov", "Capt", "Rev", "Dr", "Mr", "Mrs", "Ms", "St", "Mt", "Jr", "Sr", "Lt", "Col",
              "Gen", "No", "vs", "U.S", "Pres", "Rep")
    for m in re.finditer(r"[.!?]['\"”’]?\s+(?=[A-Z])", t):
        prev = t[:m.start()].rsplit(" ", 1)[-1]
        if prev not in abbrev and not (len(prev) == 1 and prev.isupper()):   # skip "Sen." and "Charles W."
            t = t[:m.end()].rstrip()
            break
    t = t.rstrip(".")
    if len(t) > limit:
        cuts = [m.start() for m in re.finditer(r",\s|\s[—–]\s|;\s|:\s|\s\(", t) if 30 <= m.start() <= limit]
        t = t[:cuts[-1]] if cuts else t[:limit].rsplit(" ", 1)[0] + "…"
    return t


def cover_line(e: dict) -> str:
    """The day's story in a few words, for the overview slide; its first sentence if no line fits the story."""
    key, year = e["day"].strftime("%m-%d"), str(e.get("year") or "") if e["kind"] == "dated" else ""
    if e["kind"] != "weather":
        for hooks in (RECAP_HOOKS, HOOKS if year else {}):   # an undated calendar line may be another fact
            if key in hooks and hooks[key][0] == year:
                return hooks[key][1]
    return headline(e, 62)


def render_cover(entries: list[dict], path: Path, handle: str) -> Path:
    days = [e["day"] for e in entries]
    t = almanac_theme(days[-1])
    bg, fg, lab = hexrgb(t["bg"]), hexrgb(t["fg"]), hexrgb(t["label"])
    rule = mix(t["fg"], t["bg"], 0.78)
    cv = Canvas(1080, 1350, bg)
    M = 70
    from . import art
    seal = art.seal(62 * SS, ring=False, navy=t["fg"], sand=t["bg"], accent=t["accent"])
    cv.img.paste(seal, (int(M * SS), int(54 * SS)), seal)
    cv.text((M + 74, 92), "Island Almanac", font("serif-sb", 44), fg, anchor="ls")
    cv.text((M + 76, 124), "MARTHA'S VINEYARD", font("sans-sb", 15), lab, anchor="ls", tracking=3.2)
    cv.line((M, 150), (cv.w - M, 150), rule, 2)
    rng = f"{days[0]:%B %-d} – {days[-1]:%B %-d}" if days[0].month == days[-1].month else f"{days[0]:%b %-d} – {days[-1]:%b %-d}"
    label(cv, (M, 186), rng, color=lab, size=28)
    cv.text((M - 4, 318), "This week in", font("serif-md", 92), fg, anchor="ls")
    cv.text((M - 4, 418), "island history", font("serif-md", 92), fg, anchor="ls")
    top, step, x = 460, 106, M + 218          # one big line a day: the slide is up for under four seconds
    for i, e in enumerate(entries):
        y = top + i * step
        cv.line((M, y), (cv.w - M, y), rule, 1)
        cv.text((M, y + 66), e["day"].strftime("%a").upper(), font("sans-sb", 26), lab, anchor="ls", tracking=2)
        lbl = "Fact" if e["kind"] == "fact" else short_label(e)   # a town name would be too small here
        cv.text((M + 92, y + 68), lbl, fit_font(cv, lbl, "serif-sb", 44, 112, 18), fg, anchor="ls")
        line, width = cover_line(e), cv.w - M - x
        tf = fit_font(cv, line, "serif", 46, width, 40)
        if cv.width(line, tf) <= width:
            cv.text((x, y + 68), line, tf, fg, anchor="ls")
        else:
            tf = font("serif", 36)
            for k, ln in enumerate(wrap(cv, line, tf, width, 2)):
                cv.text((x, y + 45 + 42 * k), ln, tf, fg, anchor="ls")
    cv.text((M, 1262), "The week, day by day  →", font("sans-sb", 30), fg, anchor="ls")
    cv.text((cv.w - M, 1262), handle, font("sans-md", 24), lab, anchor="rs")
    return cv.save(path)


def pick_archive(entries: list[dict]) -> tuple[dict, dict] | None:
    """The first image-bank photo that matches one of the week's stories (story, photo)."""
    try:
        items = json.loads(APPROVED.read_text())
    except (OSError, ValueError):
        return None
    for tag, rx in ARCHIVE_MATCH:
        for e in entries:
            if e["kind"] != "weather" and re.search(rx, e["text"], re.I):
                for it in items:
                    if any(tg.startswith(tag) for tg in it["tags"]):
                        return e, it
    return None


def render_archive_slide(e: dict, item: dict, path: Path, handle: str) -> Path | None:
    from PIL import Image
    import io
    r = requests.get(ARCHIVE_RAW + item["file"], timeout=60)
    if not r.ok:
        return None
    photo = Image.open(io.BytesIO(r.content)).convert("RGB")
    if photo.width > 1.8 * photo.height:      # stereograph card: two near-identical frames side by side
        w, h = photo.size
        photo = photo.crop((int(w * 0.04), int(h * 0.06), int(w * 0.5), int(h * 0.9)))
    # Its own look: deep navy, like a museum wall, with the photo matted like a framed print.
    from . import config as C
    from PIL import ImageFilter
    bg, fg, lab = hexrgb(C.NAVY), hexrgb(C.SAND), hexrgb(C.ACCENT)
    muted = mix(C.SAND, C.NAVY, 0.38)
    cv = Canvas(1080, 1350, bg)
    M = 84
    label(cv, (M, 120), "From the archives", color=lab, size=22)
    tf = fit_font(cv, item["title"], "serif-md", 46, cv.w - 2 * M, 30)
    lines = wrap(cv, item["title"], tf, cv.w - 2 * M, 2)
    y = 186
    for ln in lines:
        cv.text((M, y), ln, tf, fg, anchor="ls")
        y += tf.size / SS * 1.25
    MAT = 26                                   # cream border around the photo
    box_w, box_h, top = cv.w - 2 * M - 2 * MAT, 1250 - 110 - int(y) - 40 - 2 * MAT, int(y) + 20 + MAT
    scale = min(box_w * SS / photo.width, box_h * SS / photo.height)
    photo = photo.resize((int(photo.width * scale), int(photo.height * scale)), Image.LANCZOS)
    top = top + (box_h - photo.height / SS) / 2
    px, py = int((cv.w * SS - photo.width) / 2), int(top * SS)
    m = MAT * SS
    frame = (px - m, py - m, px + photo.width + m, py + photo.height + m)
    shadow = Image.new("RGBA", cv.img.size, (0, 0, 0, 0))
    from PIL import ImageDraw
    off = 14 * SS
    ImageDraw.Draw(shadow).rectangle((frame[0] + off // 2, frame[1] + off, frame[2] + off // 2, frame[3] + off),
                                     fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18 * SS))
    cv.img.paste(shadow, (0, 0), shadow)
    ImageDraw.Draw(cv.img).rectangle(frame, fill=hexrgb("#F6EFE2"))
    cv.img.paste(photo, (px, py))
    yb = top + photo.height / SS + MAT + 44
    date = item.get("date", "").strip("[]")
    cv.text((M, yb), f"{date}. {item['credit']}.", fit_font(cv, f"{date}. {item['credit']}.", "sans", 20, cv.w - 2 * M, 14),
            muted, anchor="ls")
    cv.text((M, 1249), "No known copyright restrictions", font("sans", 18), muted, anchor="ls")
    cv.text((cv.w - M, 1249), handle, font("sans-md", 19), lab, anchor="rs")
    return cv.save(path)


def caption(entries: list[dict], archive: tuple[dict, dict] | None) -> str:
    days = [e["day"] for e in entries]
    span = f"{days[0]:%b %-d}–{days[-1]:%-d}" if days[0].month == days[-1].month else f"{days[0]:%b %-d}–{days[-1]:%b %-d}"
    lines = [f"This week in Martha's Vineyard history · {span}", ""]
    for e in entries:
        text = e["text"] if len(e["text"]) <= 110 else headline(e).rstrip(".") + ("" if headline(e)[-1:] in "?!'’\"…" else ".")
        lead = f"{e['year']}: " if e["kind"] == "dated" else ""
        lines.append(f"{e['day']:%a}: {lead}{text}")
    if archive:
        _, it = archive
        lines += ["", f"From the archives: {it['title']} ({it['credit']})."]
    lines += ["", "Which one surprised you most?"]
    tagged = []
    for e in entries:
        tagged += almanac.handles(e)
    tagged = list(dict.fromkeys(tagged))[:3]
    if tagged:
        lines += ["", "Sources include " + " ".join(tagged)]
    lines += ["", "Island Almanac · @island_almanac · islandalmanac.com",
              "#marthasvineyard #mvhistory #onthisday #vineyardlife #islandalmanac"]
    return "\n".join(lines)
