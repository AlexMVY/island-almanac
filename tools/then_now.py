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
    "main-street-vh": dict(
        place="Main Street", town="Vineyard Haven", then="ABOUT 1940", now="2008",
        old=("main-old.png", 0, 0, 1000), new=("main-new.png", 0, 0, 1000),
        text=("The A&P, under the red roof, opened in this building in April 1938. The postcard came a little later.",
              "The same gables and bay windows in 2008, with a green roof and a music store downstairs.",
              "The whole street was rebuilt after the fire of 1883. What did you shop for here?"),
        credit=("Postcard: Tichnor Bros., Boston Public Library.\nFact: history.vineyard.net",
                "Photo: John Phelan, Wikimedia Commons, cropped, plates\nblurred. CC BY 3.0, creativecommons.org/licenses/by/3.0",
                "Images: Boston Public Library; John Phelan, cropped, plates\nblurred, CC BY 3.0, creativecommons.org/licenses/by/3.0"),
        sources=("https://commons.wikimedia.org/wiki/File:Main_Street,_Vineyard_Haven,_Mass_(70111).jpg",
                 "https://commons.wikimedia.org/wiki/File:Main_Street,_Vineyard_Haven_MA.jpg",
                 "http://history.vineyard.net/mainst/six/30/index.html")),
    "tabernacle": dict(
        place="The Tabernacle", town="Oak Bluffs", then="1888", now="2019",
        old=("tab-old.png", 0, 0, 1000), new=("tab-new.jpg", 0, 0, 1000),
        text=("An 1888 book pictured the Campground\u2019s iron Tabernacle, nine years after it was dedicated.",
              "The same cupola and stacked roofs in 2019, from the front. More than 2,000 people can sit inside.",
              "The island\u2019s high school holds its graduation here. What have you come to hear?"),
        credit=("Photo: Cottage City Illustrated, 1888, via archive.org", "Photo: Carol M. Highsmith, Library of Congress",
                "Photos: archive.org; Library of Congress. Fact: MV Times"),
        sources=("https://archive.org/details/cottagecityillus00woon/page/n22", LOC + "2019689780/",
                 "https://www.mvtimes.com/2015/08/19/the-tabernacle-turns-180/", "https://www.hmdb.org/m.asp?m=177680")),
    "edgartown-light": dict(
        place="Edgartown Harbor Light", town="Edgartown", then="ABOUT 1940", now="NOW",
        old=("ed-old.png", 0, 0, 1000), new=("ed-new.png", 0, 0, 1000),
        text=("The light about 1940, on a stone base in the harbor, with a wooden walkway across the water.",
              "The same spot now: sand, beach grass and wildflowers where the walkway used to run.",
              "The iron tower stood in Ipswich before it was lit here in June 1939. Have you climbed it?"),
        credit=("Photo: Samuel Chamberlain, Phillips Library,\nPeabody Essex Museum", "Photo: Philip Ho via Unsplash",
                "Photos: Samuel Chamberlain, Phillips Library; Philip Ho via\nUnsplash. Fact: MV Museum"),
        sources=("https://www.digitalcommonwealth.org/search/commonwealth:cz30sk46q", "https://unsplash.com/photos/3dCAU-UzhSo",
                 "https://lighthousenewengland.com/lighthouse/edgartown-harbor-light/")),
    "union-chapel": dict(
        place="Union Chapel", town="Oak Bluffs", then="LATE 1800s", now="2010",
        old=("union-old.png", 0, 0, 1000), new=("union-new.png", 0, 0, 1000),
        text=("Union Chapel was built in 1870 and open to every denomination, with a tall spire and a bell tower.",
              "The spire and the bell tower are gone, but the eight-sided roof and its pointed windows remain.",
              "Count the points on the roof in each photo. Have you been inside?"),
        credit=("Photo: Joseph W. Warren, Boston Public Library.\nFact: Vineyard Preservation Trust",
                "Photo: John Phelan, Wikimedia Commons, cropped.\nCC BY 3.0, creativecommons.org/licenses/by/3.0",
                "Photos: Boston Public Library; John Phelan, cropped,\nCC BY 3.0, creativecommons.org/licenses/by/3.0"),
        sources=("https://www.digitalcommonwealth.org/search/commonwealth:x059cf386",
                 "https://commons.wikimedia.org/wiki/File:Union_Chapel,_Oak_Bluffs_MA.jpg",
                 "https://vineyardtrust.org/property/union-chapel",
                 "https://vineyardgazette.com/news/2012/06/07/restoration-union-chapel-halfway-back-former-glory")),
    "bandstand": dict(
        place="The Bandstand", town="Oak Bluffs", then="1897", now="2018",
        old=("band-old.png", 0, 0, 1000), new=("ocean-new.jpg", 102, 198, 440),
        text=("An 1897 book pictured the bandstand in Ocean Park, with a row of cottages looking on.",
              "The park wasn\u2019t in the first plan for Oak Bluffs. Its seven acres were added in the 1867 revision.",
              "A flagpole on top then, a whale now. What else can you spot?"),
        credit=("Photo: Fifty Glimpses of Martha\u2019s Vineyard, via archive.org",
                "Photo: Gregg Squeglia on Flickr, cropped. License: CC BY 2.0,\ncreativecommons.org/licenses/by/2.0. Fact: MV Museum",
                "Photos: archive.org; Gregg Squeglia on Flickr, cropped,\nCC BY 2.0, creativecommons.org/licenses/by/2.0"),
        sources=("https://archive.org/details/fiftyglimpsesofm00chic/page/n19",
                 "https://www.flickr.com/photos/140920246@N08/41161049590",
                 "https://mvmuseum.org/wp-content/uploads/2020/03/2009-B-May.pdf")),
    "wesley-house": dict(
        place="The Wesley House", town="Oak Bluffs", then="1897", now="NOW",
        old=("wesley-old.png", 0, 0, 1000), new=("wesley-new.png", 0, 0, 1000),
        text=("The Wesley House in an 1897 book, three years after a fire destroyed the inside of the hotel.",
              "It reopened as Summercamp in 2016. The tower and the row of roof windows give it away.",
              "It is the last of the big Oak Bluffs hotels from the 1800s. Have you stayed here?"),
        credit=("Photo: Fifty Glimpses of Martha\u2019s Vineyard, via archive.org.\nFact: MV Museum",
                "Photo: Benjamin R. via Unsplash. Fact: MV Times", "Photos: archive.org; Benjamin R. via Unsplash. Fact: MV Museum"),
        sources=("https://archive.org/details/fiftyglimpsesofm00chic/page/n6", "https://unsplash.com/photos/7uUEC02unF4",
                 "https://mvmuseum.org/wp-content/uploads/2020/01/MVMQuarterlyMay2019.pdf",
                 "https://www.mvtimes.com/2016/06/01/summercamp-opening-marks-new-era-landmark-oak-bluffs-property")),
    "gay-head-light": dict(
        place="Gay Head Light", town="Aquinnah", then="1897", now="2017",
        old=("light2-old.png", 0, 0, 1000), new=("light2-new.png", 0, 0, 1000),
        text=("An 1897 book pictured visitors in an oxcart at Gay Head Light, with the keepers\u2019 house behind.",
              "In 2015, the whole brick tower was moved about 129 feet back from the crumbling cliff.",
              "Same tower, built in 1856. Match up the windows and the railings. Have you climbed it?"),
        credit=("Photo: Fifty Glimpses of Martha\u2019s Vineyard, via archive.org",
                "Photo: Kurt Kaiser, Wikimedia Commons. Fact: MV Museum", "Photos: archive.org; Kurt Kaiser, Wikimedia Commons"),
        sources=("https://archive.org/details/fiftyglimpsesofm00chic/page/n39",
                 "https://commons.wikimedia.org/wiki/File:Gay_Head_Light_lighthouse.jpg", "https://gayheadlight.org/")),
    "ocean-park-house": dict(
        place="The Corbin House", town="Oak Bluffs", then="ABOUT 1930\u201345", now="NOW",
        old=("park2-old.png", 0, 0, 1000), new=("park-new.png", 0, 0, 1000),
        text=("A postcard of Ocean Park, with striped awnings on the turreted house Philip Corbin built in 1891.",
              "The house burned down in 2001. Its owner had it rebuilt to match the original, turret and all.",
              "The path still leads to the front steps. Would you have guessed that the house is a copy?"),
        credit=("Postcard: Tichnor Bros., Boston Public Library.\nFact: Vineyard Gazette",
                "Photo: Aubrey Odom via Unsplash. Fact: Martha\u2019s Vineyard Magazine", "Images: Boston Public Library; Aubrey Odom via Unsplash"),
        sources=("https://commons.wikimedia.org/wiki/File:Cottages_at_Ocean_Park,_Oak_Bluffs,_Mass_(68475).jpg",
                 "https://unsplash.com/photos/TfyYaL5Fy-A", "https://vineyardgazette.com/news/2001/02/09/grand-old-lady-ocean-avenue",
                 "https://mvmagazine.com/news/2007/04/01/peter-norton-and-gwen-adams")),
    "west-tisbury-church": dict(
        place="Congregational Church", town="West Tisbury", then="AFTER 1895", now="2014",
        old=("wtchurch-old.png", 0, 0, 1000), new=("wtchurch-new.png", 0, 0, 1000),
        text=("The church was built in 1833 by the village cemetery. In 1866 it was rolled to this spot by horse and capstan.",
              "The same corner in 2014. Hannah Look\u2019s $200 bequest, and many chowder suppers, paid for the clock in 1895.",
              "Same clock tower, same steeple. Look for what changed at the very top. Did you spot it?"),
        credit=("Photo by Edward Lee Luce, courtesy of the\nMartha\u2019s Vineyard Museum. Fact: church history",
                "Photo: Barry Peters on Flickr, cropped. License: CC BY 2.0,\ncreativecommons.org/licenses/by/2.0. Fact: church history",
                "Photos: E. L. Luce, MV Museum; Barry Peters on Flickr,\ncropped, CC BY 2.0, creativecommons.org/licenses/by/2.0"),
        sources=("https://www.digitalcommonwealth.org/search/commonwealth:z890s067s",
                 "https://www.flickr.com/photos/barrypeters/14318754097/", "https://www.wtcongregationalchurch.org/history")),
    "old-whaling-church": dict(
        place="Old Whaling Church", town="Edgartown", then="1928\u201343", now="2010",
        old=("whaling-old.png", 0, 0, 1000), new=("whaling-new.png", 0, 0, 1000),
        text=("Shipwrights built this church in 1843 for Edgartown\u2019s Methodist whaling captains.",
              "The same six columns, without the tree. The Methodists gave the building to the Preservation Trust in 1980.",
              "Today it hosts concerts and community events. What have you seen there?"),
        credit=("Photo: Samuel Chamberlain, Phillips Library, Peabody Essex\nMuseum. Fact: Vineyard Preservation Trust",
                "Photo: John Phelan, Wikimedia Commons, cropped. CC BY 3.0,\ncreativecommons.org/licenses/by/3.0. Fact: Vineyard Gazette",
                "Photos: Samuel Chamberlain, Phillips Library; John Phelan,\ncropped, CC BY 3.0, creativecommons.org/licenses/by/3.0"),
        sources=("https://www.digitalcommonwealth.org/search/commonwealth:d791w792m",
                 "https://commons.wikimedia.org/wiki/File:Old_Whaling_Church,_Edgartown_MA.jpg",
                 "https://vineyardtrust.org/property/old-whaling-church",
                 "https://vineyardgazette.com/news/1980/07/18/preservation-society-gains-historic-whaling-church")),
    "circuit-avenue": dict(
        place="Circuit Avenue", town="Oak Bluffs", then="ABOUT 1930\u201345", now="2008",
        old=("circuit-old.png", 0, 0, 1000), new=("circuit-new.png", 0, 0, 1000),
        text=("A postcard of Circuit Avenue, when Sarin\u2019s sold clothing and dry goods under the curved roof.",
              "The same curved roof in August 2008, with The Black Dog and Glimpse of Tibet signs out front.",
              "The street was first called just \u201cThe Circuit.\u201d Which shop here do you remember best?"),
        credit=("Postcard: Tichnor Bros., Boston Public Library",
                "Photo: 6SN7 on Flickr, cropped, plate blurred.\nCC BY 2.0, creativecommons.org/licenses/by/2.0",
                "Images: Boston Public Library; 6SN7 on Flickr, cropped, CC BY\n2.0, creativecommons.org/licenses/by/2.0. Fact: MV Museum"),
        sources=("https://commons.wikimedia.org/wiki/File:Circuit_Ave.,_Oak_Bluffs,_Mass_(77458).jpg",
                 "https://www.flickr.com/photos/47800690@N03/4658348386/",
                 "https://mvmuseum.org/wp-content/uploads/2020/04/1980-A-Feb.pdf")),
    "old-sculpin": dict(
        place="Old Sculpin Gallery", town="Edgartown", then="1928\u201343", now="NOW",
        old=("sculpin-old.png", 0, 0, 1000), new=("sculpin-new.png", 0, 0, 1000),
        text=("Manuel Swartz Roberts ran his boat shop here for about fifty years. Friends called him \u201cOld Sculpin.\u201d",
              "Now it\u2019s the Old Sculpin Gallery, dressed for Christmas. It has shown island art since the 1950s.",
              "The corner post, the door and the slanted barn boards are still here. What else do you spot?"),
        credit=("Photo: Samuel Chamberlain, Phillips Library, Peabody\nEssex Museum. Fact: Vineyard Preservation Trust",
                "Photo: Island Almanac. Fact: Vineyard Preservation Trust",
                "Photos: Samuel Chamberlain, Phillips Library, Peabody\nEssex Museum; Island Almanac"),
        sources=("https://www.digitalcommonwealth.org/search/commonwealth:ng454966c",
                 "https://vineyardtrust.org/property/old-sculpin", "https://oldsculpingallery.org/mission-history")),
    "marine-hospital": dict(
        place="Old Marine Hospital", town="Vineyard Haven", then="1895", now="2019",
        old=("marine-old.png", 0, 0, 1000), new=("marine-new.png", 0, 0, 1000),
        text=("The U.S. Marine Hospital, in the government\u2019s 1895 report. It opened that December to treat sick and injured sailors.",
              "It closed in 1952 and later housed a summer camp. Since March 2019 it has been the Martha\u2019s Vineyard Museum.",
              "Same fan window, same porches, same front steps. Have you been inside?"),
        credit=("Photo: U.S. Marine-Hospital Service annual report.\nFact: Martha\u2019s Vineyard Museum",
                "Photo: M V D H P, Wikimedia Commons, cropped and\nbrightened. CC BY-SA 4.0, creativecommons.org/licenses/by-sa/4.0",
                "Photos: U.S. Marine-Hospital Service; M V D H P. This Story:\nCC BY-SA 4.0, creativecommons.org/licenses/by-sa/4.0"),
        sources=("https://archive.org/details/b31853298/page/n84",
                 "https://commons.wikimedia.org/wiki/File:Martha%27s_Vineyard_Museum_-_frontside.jpg",
                 "https://mvmuseum.org/wp-content/uploads/2024/01/2023-B-May-Digital-FINAL-compressed.pdf")),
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
