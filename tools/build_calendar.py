"""Build islandmorning/almanac_data/calendar.csv: one entry for every day of the year.

Dated events go on their own day. WEATHER_SHARE can set aside part of the year
for "weather" days filled at post time from Edgartown's NOAA records; it is 0 now
(all island facts), and weather days only appear if the fact pool runs short. Every other day gets an undated island fact, varying the drawing and town
so neighbors don't repeat. Facts beyond what the year needs are kept as spares.

Re-run after adding to events.py:  python tools/build_calendar.py
"""
import csv
import datetime as dt
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from islandmorning.almanac_data.events import DATED, FACTS, SOURCES, is_somber  # noqa: E402

OUT = ROOT / "islandmorning" / "almanac_data" / "calendar.csv"
days = [dt.date(2028, 1, 1) + dt.timedelta(d) for d in range(366)]      # 2028 is a leap year

dated = {}
for m, d, y, text, town, art, src in DATED:
    dated.setdefault((m, d), []).append((y, text, town, art, src))

gaps = [day for day in days if (day.month, day.day) not in dated]
rng = random.Random(1602)                      # fixed seed: same calendar every build

# Days already posted keep their entry, so nothing that went out repeats later in the year.
# Every date from the first post (Dec 6, 2026) through today, Eastern time, locks itself,
# so the list never goes stale. Once a full year has posted, every day is locked.
FIRST_POST = dt.date(2026, 12, 6)
try:
    from zoneinfo import ZoneInfo
    _today = dt.datetime.now(ZoneInfo("America/New_York")).date()
except Exception:
    _today = dt.date.today()
LOCKED = {(FIRST_POST + dt.timedelta(n)).strftime("%m-%d")
          for n in range(min(366, max(0, (_today - FIRST_POST).days + 1)))}
kept = {}
if OUT.exists():
    with OUT.open() as f:
        for r in csv.DictReader(f):
            if r["date"] in LOCKED:
                kept[r["date"]] = r
kept_text = {r["text"] for r in kept.values()}

pool = [f for f in FACTS if f[0] not in kept_text]
rng.shuffle(pool)
# Best first: island sources (Gazette, MV Times, museum) before Wikipedia, and facts
# tied to a specific year before general ones. The rest become the spares.
def _rank(f):
    wiki = SOURCES.get(f[3], ('',))[0].startswith('Wikipedia')
    has_year = bool(re.search(r"\b1[6-9]\d\d\b|\b20[0-2]\d\b", f[0]))
    return (wiki, not has_year)
pool.sort(key=_rank)
gaps = [day for day in gaps if day.strftime("%m-%d") not in kept]

WEATHER_SHARE = 0.0
n_gap = len(gaps)
n_weather = max(round(len(days) * WEATHER_SHARE), n_gap - len(pool))
weather_idx = {int((k + 0.5) * n_gap / n_weather) for k in range(n_weather)} if n_weather else set()

rows, last_art, last_town = {}, None, None
for i, day in enumerate(gaps):
    if i in weather_idx or not pool:
        rows[day] = ("weather", "", "", "Edgartown", "thermometer", "noaa")
        continue
    pick = next((f for f in pool if f[2] != last_art and f[1] != last_town), pool[0])
    pool.remove(pick)
    text, town, art, src = pick
    rows[day] = ("fact", "", text, town, art, src)
    last_art, last_town = art, town

# A record reading (coldest, warmest, inches of snow...) gives way to a history story from the same
# day when there is one; named storms stay. The records still show on the website's day pages.
RECORD = re.compile(r"\b(coldest|warmest|hottest|wettest|snowiest|driest|degrees|below zero|inches of (snow|rain))\b", re.I)
WEATHERY = re.compile(r"\b(snow|blizzard|hurricane|storm|gale|nor.?easter|coldest|warmest|hottest|wettest|snowiest|degrees|below zero|rain|cyclone|tropical)\b", re.I)
# Hand-picked Instagram stories: where a day has a stronger story than the first one listed,
# (year, opening words) names it. Reviewed Dec 2026; the others stay with the first.
PICK = {
    '07-30': (1942, 'The Navy blew up a live depth charge'),
    '09-15': (1946, 'The first Striped Bass Derby began'),
    '09-16': (1854, 'Around this date, a borrowed dress'),
    '07-15': (1962, "President Kennedy's cruiser"),
    '08-17': (1994, 'Princess Diana flew home'),
    '04-05': (1933, 'The U.S. Geographic Board gave'),
    '04-22': (1970, 'On the first Earth Day'),
    '04-30': (1870, "Gay Head was incorporated"),
    '04-13': (1954, 'All six towns voted yes'),
    '12-30': (1895, 'The new U.S. Marine Hospital'),
    '11-24': (2015, 'The new Lagoon Pond drawbridge'),
    '06-14': (2012, 'Island Grown Initiative'),
    '05-08': (1822, 'Congress made the road'),
    '04-07': (1702, 'Judge Samuel Sewall rode to Gay Head'),
    '01-17': (1889, 'Explorer C. Suydam Cutting'),
    '01-01': (1971, 'The Black Dog Tavern opened in Vineyard Haven, C'),
    '01-03': (1841, 'The whaleship Acushnet sailed under Capt. Valent'),
    '01-07': (1839, 'Mary Hillman of Tisbury, nearly 80, petitioned C'),
    '01-09': (1863, 'Near the Falklands, Capt. John Luce of Tisbury f'),
    '01-10': (1854, 'Charles Shearer was born into slavery'),
    '01-21': (2020, "The Steamship Authority's online opening for sum"),
    '01-27': (1984, "An appeals court upheld the Allens' title to All"),
    '01-28': (1912, 'Jackson Pollock was born. Through 1937 he spent '),
    '02-02': (1883, 'Cottage City officials came to remove Eunice Roc'),
    '02-12': (1938, 'Judy Blume was born. She summers on the Vineyard'),
    '02-14': (1951, 'Gay Head celebrated the arrival of electricity o'),
    '03-16': (1642, "The grant of the township of Martha's Vineyard t"),
    '03-22': (1717, 'Rev. William Homes found sheep buried since the '),
    '03-24': (1921, 'People cut through Norton Point by hand, making '),
    '03-25': (1939, 'Matthew Henson, who reached'),
    '03-26': (1943, "The Martha's Vineyard Naval Auxiliary Air Statio"),
    '03-30': (1891, 'A bill was reported to split Tisbury and make it'),
    '04-01': (1960, 'Steamship Authority crews went on strike. The wa'),
    '04-03': (1932, 'The search for the Lindbergh baby came to the Vi'),
    '04-06': (1909, 'Matthew Henson reached what he believed was the '),
    '04-09': (1898, 'Paul Robeson was born. He later stayed at Sheare'),
    '04-12': (1775, 'A week before Lexington and Concord, the island '),
    '04-15': (2008, 'Tisbury voters split exactly 690 to 690 on allow'),
    '04-18': (1906, 'At 3 a.m. a Gay Head surfman burned a Coston fla'),
    '04-21': (1913, "Gay Head's keeper Robert Pierce and its former k"),
    '04-26': (1902, 'Andrew Carnegie gave Edgartown $4,000 to build a'),
    '05-01': (2020, 'The Sentinel, the clay pillar at Lucy Vincent Be'),
    '05-04': (1895, 'Vineyard whaler George Cleveland was shanghaied '),
    '05-07': (1998, 'The state approved the act renaming the town of '),
    '05-09': (1918, 'Mike Wallace of 60 Minutes was born. He kept a h'),
    '05-10': (2026, 'A gray seal on Lucy Vincent Beach was found with'),
    '05-12': (1916, 'A wildfire near West Tisbury burned 20 square mi'),
    '05-15': (1997, 'Gay Head voted 79 to 76 to rename itself Aquinna'),
    '05-16': (1653, 'Edgartown told Mayhew to buy part of Ogkeshkuppe'),
    '05-17': (1664, "A deed named the neck Quanaymes, 'the long fish,"),
    '05-19': (1780, "New England's Dark Day: smoke and cloud turned m"),
    '05-22': (1879, 'The first Cottage City Star was printed'),
    '05-23': (1908, 'Dancer Isabel Washington Powell was born. She an'),
    '05-26': (2011, 'At Harvard, Aquinnah Wampanoag Tiffany Smalley a'),
    '06-03': (2005, "Jawsfest '05 opened, with more than 25 of the or"),
    '06-04': (1918, 'During the U-boat scare, the liner City of Colum'),
    '06-10': (2011, "The Martha's Vineyard Sharks played their first "),
    '06-13': (1693, "A province law named the 'Islands of Capawock, a"),
    '06-18': (1933, 'President Franklin Roosevelt sailed into Edgarto'),
    '06-17': (1914, 'John Hersey was born. The author of Hiroshima la'),
    '06-21': (1974, 'Jaws shot its Fourth of July beach scene at Stat'),
    '06-23': (1930, 'Gay Head held its first powwow in about 250 year'),
    '06-27': (1974, 'Jaws filmed the cardboard-fin prank at State Bea'),
    '06-29': (1862, 'Laura Jernegan was born in Edgartown. At six she'),
    '06-30': (1924, 'The Island ferry Sankaty caught fire at her New '),
    '07-01': (1799, 'President John Adams signed the proclamation set'),
    '07-04': (1844, 'Edgartown held its first Fourth of July parade, '),
    '07-09': (1842, 'Herman Melville deserted the whaleship Acushnet '),
    '07-12': (1923, "The Dukes County Historical Society, today's Mar"),
    '07-19': (1974, 'Photographer Peter Vandermark had one day on the'),
    '07-25': (2026, 'Oak Bluffs threw a 150th birthday party for the '),
    '07-27': (1743, 'Esther, an enslaved woman bound in the hold of t'),
    '07-29': (1908, 'Camping near Menemsha, the Harris family logged '),
    '08-01': (1827, "The first known camp meeting on Martha's Vineyar"),
    '08-04': (1965, "Frank Sinatra's chartered 168-foot yacht"),
    '08-05': (1941, 'At dawn in Menemsha Bight, President Roosevelt s'),
    '08-08': (2004, 'Vern Laux spotted a red-footed falcon over Katam'),
    '08-09': (2019, 'The first Beach Road Weekend festival opened in '),
    '08-25': (2011, 'Hurricane Irene scrubbed the Bucket Regatta'),
    '08-21': (1974, 'Bruce, the mechanical shark from Jaws, had his f'),
    '08-22': (1670, "The first Native church on Martha's Vineyard was"),
    '08-28': (1998, 'President Clinton joined Rep. John Lewis at Unio'),
    '08-29': (1862, "Eighteen-year-old 'Charlie Mac' Vincent left Edg"),
    '08-30': (1995, 'James Taylor and Carly Simon reunited on stage a'),
    '09-06': (1882, 'President Chester Arthur went fishing off Menems'),
    '09-07': (1974, 'The Jaws crew filmed the shark leaping onto the '),
    '09-11': (1681, 'Gay Head sachem Metaark and his chief men declar'),
    '09-14': (1871, "Trapped in Arctic ice, the whaling fleet's crews"),
    '09-26': (1950, 'Women sat on a Massachusetts state court jury fo'),
    '09-28': (2010, 'Jessie Little Doe Baird, who leads the revival o'),
    '10-11': (1902, 'Painter Virginia Berresford was born. She later '),
    '10-16': (1981, 'After fishing all night off Cape Poge, Kib Bramh'),
    '10-17': (1897, "Chilmark's George Fred Tilton, third mate of an "),
    '10-22': (1652, "Rev. Thomas Mayhew Jr. wrote of 'Nope, the India"),
    '10-25': (1870, "In Gay Head's first months as a town, every offi"),
    '11-01': (1930, 'The Coast Guard seized the British rumrunner Maz'),
    '11-03': (1972, 'Carly Simon and James Taylor married. Both had s'),
    '11-08': (1896, 'Henry Beetle Hough was born. He got the Vineyard'),
    '11-28': (1857, 'Frederick Douglass spoke at the Edgartown town h'),
    '11-29': (1908, 'Adam Clayton Powell Jr. was born. He and his wif'),
    '11-30': (1667, 'Rev. John Cotton left the Vineyard for Plymouth '),
    '12-15': (1882, 'The Gazette announced a lending library at Quits'),
    '12-18': (2019, 'Chilmark Chocolates closed after 33 years'),
    '12-19': (1715, "Referees ruled that Chappaquiddick's Native peop"),
    '12-21': (1891, "Vineyard Haven residents met at Charles Strahan'"),
    '12-23': (1974, 'The Wampanoag Tribal Council filed its land clai'),
    '12-24': (1891, 'A company proposed an electric trolley'),
    '12-31': (1922, "Vineyard Haven's 1845 Methodist church burned."),
    # m34 whaling and Jaws picks (Dec 18 2026)
    '02-08': (1891, 'Wintering at Herschel Island'),
    '03-06': (1974, 'At the Kelley House, young director'),
    '04-24': (1974, 'Jaws nearly sailed home'),
    '01-04': (1780, 'Jose Diaz, believed'),
    '01-31': (1931, 'Cape Poge keeper Henry'),
    '02-04': (1822, 'Deborah Luce'),
    '02-19': (1862, 'Mary Abba Marchant'),
    '02-23': (1881, 'The supply ship Verbena'),
    '03-20': (1906, 'The schooner Rose Mueller'),
    '07-17': (1912, 'The first car on Chappaquiddick'),
    '07-22': (1844, 'German fossil hunter'),
    '10-19': (1825, 'Baptists sailed'),
    '11-17': (1868, 'Edgartown marched'),
    '11-21': (1903, 'Arctic ice crushed'),
    '12-07': (1801, 'Word went out'),
    '11-05': (1837, 'The whaleship Aurora sailed'),
    # m38 picks (Jan 2 2027)
    '05-31': (1824, 'Jeremiah Pease of Edgartown wrote'),
    '09-04': (1855, "The Martha's Vineyard Bank"),
    '10-28': (1872, 'People who wanted to break away'),
    # m39 picks (Jan 2 2027)
    '01-08': (1847, 'A letter in the Gazette scolded'),
    '03-12': (1873, 'A Vineyard Haven letter writer'),
    '08-07': (2024, 'George Clinton brought Parliament-Funkadelic'),  # Alex's choice over Webster 1849
}

for (m, d), items in dated.items():
    first = items[0]
    want = PICK.get(f"{m:02d}-{d:02d}")
    if want:
        hit = [it for it in items if it[0] == want[0] and it[1].startswith(want[1])]
        assert hit, f"PICK for {m:02d}-{d:02d} matches no story"
        first = hit[0]
    if not want and RECORD.search(first[1]):
        alt = [it for it in items if not WEATHERY.search(it[1]) and not is_somber(m, d, it[0], it[1])]
        if alt:
            first = alt[0]
    y, text, town, art, src = first
    if f"{m:02d}-{d:02d}" not in kept:
        rows[dt.date(2028, m, d)] = ("dated", y, text, town, art, src)

with OUT.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "kind", "year", "text", "town", "art", "source", "url"])
    for day in days:
        if day.strftime("%m-%d") in kept:
            r = kept[day.strftime("%m-%d")]
            w.writerow([r[k] for k in ("date", "kind", "year", "text", "town", "art", "source", "url")])
            continue
        kind, y, text, town, art, src = rows[day]
        name, url = SOURCES.get(src, ("NOAA / Northeast Regional Climate Center", "https://www.rcc-acis.org/"))
        w.writerow([day.strftime("%m-%d"), kind, y, text, town, art, name, url])

counts = {k: sum(1 for r in rows.values() if r[0] == k) + sum(1 for r in kept.values() if r["kind"] == k) for k in ("dated", "fact", "weather")}
print(f"wrote {OUT.relative_to(ROOT)}: {counts}, spare facts: {len(pool)}")
