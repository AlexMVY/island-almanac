"""Make the Then & Now Stories: an old photo, a wipe to a recent one, both together.

    python tools/then_now.py PHOTO_DIR [key ...] [--stills]

PHOTO_DIR holds the full-size photos named in ITEMS; they are not kept in this public repo, because some of
the licenses don't allow handing the photo on by itself. Only the finished videos are kept, in
islandmorning/then_now/. Stories have no caption, so every credit a license asks for is on screen.
Allowed: public domain, CC0, CC BY (with credit), Pexels, Unsplash. Not NC or ND. CC BY-SA only where the owner
of the project agreed (grant-cottage), and that Story says so on screen."""
from __future__ import annotations

import datetime as dt
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageDraw  # noqa: E402

from islandmorning import art, music  # noqa: E402
from islandmorning.render import font, hexrgb, wrap  # noqa: E402
from islandmorning.thursday import _down, _ease, _fade, _layer  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
OUT = ROOT / "islandmorning" / "then_now"
SONG = ROOT / "islandmorning" / "story_music" / "downtown-boogie-15s.mp3"
W, H, M, PH, FPS, END = 1080, 1920, 84, 1150, 30, 15.0     # Instagram covers the top 250 and the bottom 310
BG, INK, ACC, PAPER, GREY = "#F4ECDD", "#1F3044", "#B4512F", "#FFFBF3", "#6A6A66"
LOC = "https://www.loc.gov/item/"

# old, new: file, then the left, top and width of the crop in units of a 1000-wide picture
ITEMS = {
    "gay-head-cliffs": dict(
        place="Gay Head Cliffs", town="Aquinnah", then="EARLY 1900s", now="NOW",
        old=("cliffs-old.jpg", 100, 5, 690), new=("cliffs-new.jpg", 460, 11, 410),
        text=("A photographer aimed a glass-plate camera at the cliffs, sometime between 1900 and 1906.",
              "By 2012, the cliff edge near Gay Head Light had worn back as much as 260 feet since 1870.",
              "Green has filled in where there was bare clay. What change do you notice first?"),
        credit=("Photo: Detroit Publishing Co., Library of Congress", "Photo: MV Vacation via Pexels. Fact: Gay Head Lighthouse",
                "Photos: Library of Congress; MV Vacation via Pexels"),
        sources=(LOC + "2016803062/", "https://www.pexels.com/photo/40777538/", "https://gayheadlight.org/")),
    "tucker-cottage": dict(
        place="Dr. Tucker\u2019s Cottage", town="Oak Bluffs", then="1875", now="2014",
        old=("tucker-old.jpg", 60, 40, 860), new=("tucker-new.jpg", 295, 0, 704),
        text=("In August 1874, President Grant watched the fireworks from the balcony. This photo is from the next year.",
              "The house was remodeled in 1877, and it still faces Ocean Park.",
              "One house, two very different looks. Which would you pick, the bunting or the tower?"),
        credit=("Photo: Library of Congress. Fact: Vineyard Gazette, 1874",
                "Photo: kowarski on Flickr, cropped. License: CC BY 2.0,\ncreativecommons.org/licenses/by/2.0",
                "Photos: Library of Congress; kowarski on Flickr, cropped,\nCC BY 2.0, creativecommons.org/licenses/by/2.0"),
        sources=(LOC + "2018649914/", "https://www.flickr.com/photos/27728232@N00/14773664239",
                 "https://vineyardgazette.com/news/1874/08/28/arrival-president-grant",
                 "https://en.wikipedia.org/wiki/Dr._Harrison_A._Tucker_Cottage")),
    "vineyard-haven-harbor": dict(
        place="Vineyard Haven Harbor", town="Tisbury", then="1892", now="2019",
        old=("harbor-old.jpg", 400, 20, 590), new=("harbor-new.jpg", 400, 0, 575),
        text=("August 7, 1892: the New York Yacht Club fleet lies at anchor in the harbor, dressed in signal flags.",
              "The same harbor in 2019. The schooner Shenandoah has been a familiar sight here since the summer of 1964.",
              "Flags and steam yachts then, schooners and work barges now. Which harbor would you rather row across?"),
        credit=("Photo: Detroit Publishing Co., Library of Congress",
                "Photo: Carol M. Highsmith, Library of Congress. Fact: Vineyard Gazette", "Photos: Library of Congress"),
        sources=(LOC + "2016794411/", LOC + "2019689751/", "https://vineyardgazette.com/?p=121237")),
    "gay-head-light": dict(
        place="Gay Head Light", town="Aquinnah", then="EARLY 1900s", now="NOW",
        old=("light-old.jpg", 420, 90, 575), new=("light-new.jpg", 455, 75, 410),
        text=("In the early 1900s, Gay Head Light stood above bare clay, with a cluster of buildings around it.",
              "The cliff edge crept closer. In 2015, the whole brick tower was moved about 129 feet back.",
              "Same tower, built in 1856, on a new spot. Have you climbed it?"),
        credit=("Photo: Detroit Publishing Co., Library of Congress", "Photo: Phil Evenden via Pexels. Fact: MV Museum",
                "Photos: Library of Congress; Phil Evenden via Pexels"),
        sources=(LOC + "2016802621/", "https://www.pexels.com/photo/11482413/", "https://gayheadlight.org/")),
    "ocean-park": dict(
        place="Ocean Park", town="Oak Bluffs", then="ABOUT 1930\u201345", now="2018",
        old=("ocean-old.jpg", 306, 46, 514), new=("ocean-new.jpg", 40, 130, 500),
        text=("A postcard from the 1930s or \u201940s: flower beds, iron posts and a path to the bandstand.",
              "The park wasn\u2019t in the first plan for Oak Bluffs. Its seven acres were added in the 1867 revision.",
              "A bandstand and a curving path are still here. What would you bring back from the postcard?"),
        credit=("Postcard: Tichnor Bros., Boston Public Library",
                "Photo: Gregg Squeglia on Flickr, cropped. License: CC BY 2.0,\ncreativecommons.org/licenses/by/2.0. Fact: MV Museum",
                "Images: Boston Public Library; Gregg Squeglia on Flickr,\ncropped, CC BY 2.0, creativecommons.org/licenses/by/2.0"),
        sources=("https://commons.wikimedia.org/wiki/File:Entrance_to_Ocean_Park,_Oak_Bluffs,_Mass_(62939).jpg",
                 "https://www.flickr.com/photos/140920246@N08/41161049590",
                 "https://mvmuseum.org/wp-content/uploads/2020/03/2009-B-May.pdf")),
    "campground-cottages": dict(
        place="Campground Cottages", town="Oak Bluffs", then="THEN", now="2019",
        old=("trinity-old.jpg", 170, 0, 820), new=("trinity-new.jpg", 245, 8, 575),
        text=("People gather on the front steps in Trinity Park, in an old photo that carries no date.",
              "A different row in 2019, with similar little balconies. The campground had about 500 cottages in 1880.",
              "More than 300 are left. Which color would you paint yours?"),
        credit=("Photo: Library of Congress", "Photo: Carol M. Highsmith, Library of Congress.\nFact: National Park Service",
                "Photos: Library of Congress. Fact: National Park Service"),
        sources=(LOC + "2018649919/", LOC + "2019689772/", "https://npgallery.nps.gov/NRHP/GetAsset/NHLS/05000458_text")),
    "grant-cottage": dict(
        place="President Grant\u2019s Visit", town="Oak Bluffs", then="1874", now="2009",
        old=("grant-old.jpg", 509, 34, 408), new=("grant-new.jpg", 0, 0, 999),
        text=("August 1874: President Ulysses S. Grant, seated at right, on the porch of Bishop Haven\u2019s cottage.",
              "The cottage still stands at 10 Clinton Avenue. Look for the same pointed door and windows.",
              "The President and Mrs. Grant stayed here on their visit. Have you walked past it?"),
        credit=("Photo: C.H. Shute & Son, Library of Congress. Fact: MV Museum",
                "Photo: Le grand Cricri, Wikimedia Commons, cropped and\nbrightened. CC BY-SA 3.0, creativecommons.org/licenses/by-sa/3.0",
                "Photos: Library of Congress; Le grand Cricri. This Story:\nCC BY-SA 3.0, creativecommons.org/licenses/by-sa/3.0"),
        sources=(LOC + "2017660516/", "https://commons.wikimedia.org/wiki/File:Bishop_gilbert_haven_cottage;_Oak_Bluffs,_Martha%27s_Vineyard,_U.S..jpg",
                 "https://mvmuseum.org/wp-content/uploads/2020/04/1987-C-Aug.pdf", "https://www.hmdb.org/m.asp?m=177684")),
}


def crop(folder: Path, spec: tuple) -> Image.Image:
    name, x, y, w = spec
    im = Image.open(folder / name).convert("RGB")
    k = im.width / 1000
    box = [round(v * k) for v in (x, y, x + w, y + w * PH / W)]
    if box[2] > im.width + 2 or box[3] > im.height + 2:
        raise ValueError(f"{name}: the crop {box} runs off the photo {im.size}")
    return im.crop(box).resize((W * 2, PH * 2), Image.LANCZOS)


def zoomed(im: Image.Image, t: float) -> Image.Image:
    w, h = im.width / (1 + .05 * t / END), im.height / (1 + .05 * t / END)
    x, y = (im.width - w) / 2, (im.height - h) / 2
    return im.resize((W, PH), Image.BICUBIC, box=(x, y, x + w, y + h))


def pill(txt: str, right: bool, fill: str) -> Image.Image:
    L, f = _layer(), font("sans-sb", 38)
    w = L.width(txt, f, 3) + 64
    x, y = (W - 48 - w if right else 48), PH - 116
    L.rrect((x, y, x + w, y + 78), 39, fill=hexrgb(fill))
    L.text((x + 32, y + 53), txt, f, hexrgb(PAPER), anchor="ls", tracking=3)
    return _down(L)


def base() -> Image.Image:
    from islandmorning.render import SS
    L = _layer()
    seal = art.seal(56 * SS, ring=False, navy=INK, sand=BG, accent=ACC)
    L.img.paste(seal, (M * SS, (PH + 28) * SS), seal)
    f = font("sans-sb", 30)
    L.text((M + 74, PH + 67), "THEN & NOW", f, hexrgb(INK), anchor="ls", tracking=4)
    L.text((M + 74 + L.width("THEN & NOW", f, 4) + 20, PH + 67), "Island Almanac", font("serif-it", 32), hexrgb(INK), anchor="ls")
    im = Image.new("RGB", (W, H), BG).convert("RGBA")
    im.alpha_composite(_down(L))
    return im


def words(ep: dict, i: int) -> Image.Image:
    L, y, f = _layer(), PH + 158, font("serif-md", 60)
    L.text((M, y), ep["place"], f, hexrgb(INK), anchor="ls")
    L.text((M + L.width(ep["place"], f) + 20, y), ep["town"], font("serif-it", 38), hexrgb(ACC), anchor="ls")
    lines = wrap(L, ep["text"][i], font("serif", 46), W - 2 * M, 4)
    if len(lines) > 3:
        raise ValueError(f"{ep['place']}: text {i + 1} is too long")
    for k, ln in enumerate(lines):
        L.text((M, y + 70 + 58 * k), ln, font("serif", 46), hexrgb(INK), anchor="ls")
    cr = ep["credit"][i].split("\n")
    for k, ln in enumerate(cr):
        if L.width(ln, font("serif-it", 28)) > W - 2 * M:
            raise ValueError(f"credit too wide: {ln}")
        L.text((M, 1606 - 35 * (len(cr) - 1 - k)), ln, font("serif-it", 28), hexrgb(GREY), anchor="ls")
    return _down(L)


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def share(t: float) -> float:
    """How much of the picture shows the recent photo: half, all, then half again to finish."""
    return .5 * smooth(t - 4.6) + .5 * smooth(t - 6.8) - .5 * smooth((t - 11.6) / .8)


def make(key: str, folder: Path):
    ep = ITEMS[key]
    old, new, bg = crop(folder, ep["old"]), crop(folder, ep["new"]), base()
    p1, p2, txt = pill(ep["then"], False, INK), pill(ep["now"], True, ACC), [words(ep, i) for i in range(3)]

    def frame(t: float) -> Image.Image:
        f, s = bg.copy(), share(t)
        x = int(W * (1 - s))
        if s < 1:
            f.paste(zoomed(old, t).crop((0, 0, x, PH)), (0, 0))
        if s > 0:
            f.paste(zoomed(new, t).crop((x, 0, W, PH)), (x, 0))
        if 0 < s < 1:
            ImageDraw.Draw(f).rectangle((x - 4, 0, x + 3, PH - 1), fill=hexrgb(PAPER))
        if s < 1:
            f.alpha_composite(_fade(p1, 1 - max(0, (s - .5) * 3)))
        if s > 0:
            f.alpha_composite(_fade(p2, min(1, s * 2.2)))
        a = lambda u: _ease((t - u) / .45)  # noqa: E731
        if t < 5.6:
            f.alpha_composite(_fade(txt[0], 1 - a(5.15)))
        elif t < 11.7:
            f.alpha_composite(_fade(txt[1], a(5.6) * (1 - a(11.25))))
        else:
            f.alpha_composite(_fade(txt[2], a(11.7)))
        return f.convert("RGB")
    return frame


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--stills"]
    folder, keys = Path(args[0]), args[1:] or list(ITEMS)
    OUT.mkdir(exist_ok=True)
    for key in keys:
        fr = make(key, folder)
        if "--stills" in sys.argv:
            for t in (2, 6.3, 9, 14):
                fr(t).save(folder / f"still-{key}-{t}.jpg", quality=90)
            continue
        wav = music.excerpt(SONG, dt.date(2027, 1, 2) + dt.timedelta(days=list(ITEMS).index(key)), END, folder / f"{key}.wav")
        p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(FPS),
             "-i", "-", "-i", str(wav), "-t", str(END), "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-maxrate", "4M",
             "-bufsize", "8M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
             "-movflags", "+faststart", str(OUT / f"{key}.mp4")], stdin=subprocess.PIPE)
        for i in range(int(END * FPS)):
            p.stdin.write(fr(i / FPS).tobytes())
        p.stdin.close()
        if p.wait():
            raise SystemExit(f"ffmpeg failed on {key}")


if __name__ == "__main__":
    main()
