# Island Morning

Automated Martha's Vineyard conditions for Instagram (@islandmorning.mv).

| Command | What it does | Schedule |
|---|---|---|
| `daily` | 1:1 feed post: temp & sky, wind, water temp & waves, Vineyard Haven high tides (Oak Bluffs as a subline), sunrise/sunset/moon, unofficial boat outlook, credit, "Updated" time | 6:30 a.m. |
| `alerts` | 9:16 Story for each **new** NWS marine/coastal alert (Small Craft Advisory, Gale, Coastal Flood, etc.) | every 15 min |
| `weekend` | Saturday/Sunday outlook post | Fridays at noon |
| `traffic` | Harbor traffic Story: map of passenger vessels in Vineyard Sound from live AIS, with heading arrows, "At Vineyard Haven" / "Toward Woods Hole · 14 kn" | 6:35 a.m. |
| `almanac` | Island Almanac "on this day" card (4:5) for a **second** Instagram account | 8:00 a.m. |
| `check` | Confirms every station/zone ID resolves and your Instagram token works | after setup |
| `avatar` | Renders the profile picture (sunrise mark on navy) | once |

## Data sources

All public, no keys needed: NWS `api.weather.gov` (forecast, KMVY observation, Vineyard Sound marine forecast, active alerts), NOAA CO-OPS tide predictions (8448157 Vineyard Haven, 8448208 Oak Bluffs) and NDBC buoy 44020. Sunrise, sunset and moon phase are calculated locally. Steamship Authority status, the Chappy Ferry and webcams are left out on purpose.

If any source other than the NWS land forecast fails, the post goes out with "—" in that spot. If the land forecast itself fails, nothing is posted and the command exits with code 2.

**Boat outlook** (`outlook.py`) is a heuristic based on the Vineyard Sound marine forecast and active alerts. Each rendering of it says "Unofficial · confirm with SSA."

- *Rough*: a gale/storm warning, sustained wind ≥30 kt, gusts ≥40 kt or seas ≥7 ft.
- *Choppy*: a Small Craft Advisory, fog, sustained wind ≥20 kt, gusts ≥28 kt or seas ≥4 ft.
- *Routine*: anything below those levels.

You can tune the thresholds in `config.py`.

## Setup

1. **Instagram.** Convert the account to a Professional (Business) account and link it to a Facebook Page. Then create a Meta app with the `instagram_basic`, `instagram_content_publish`, `pages_show_list` and `pages_read_engagement` permissions. Put the IG user ID and a long-lived token in `.env`. For a token that doesn't expire, use a Business Manager **system user** token. A regular long-lived token expires after about 60 days.
2. **Image hosting.** The API downloads each image from a public URL. The simplest option is a Cloudflare R2 bucket with public access turned on (free tier, no egress fees). Any S3-compatible bucket works. You can also use `IM_HOST_MODE=local` if a web server is already serving a folder.
3. **Install.**
   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cp .env.example .env   # fill it in
   .venv/bin/python -m islandmorning check
   .venv/bin/python -m islandmorning daily --dry-run   # renders to out/, posts nothing
   ```
4. **Schedule.** You have two options:
   - **Always-on machine** (e.g. a Raspberry Pi or a small VPS): use `deploy/crontab.txt`.
   - **GitHub Actions**: use `.github/workflows/island-morning.yml` and add the `.env` values as repository secrets. Checking alerts every 15 minutes takes about 3,000 Actions minutes a month. That's free on a public repo, and your secrets stay private there. On a private repo, change the schedule to `*/30`.

Try it offline with `python -m islandmorning daily --sample` (it uses bundled fixtures and never posts).

## Martha's Vineyard tagging (`tagging.py`)

- **Hashtags.** Instagram allows a maximum of 5 per post. Each post gets `#marthasvineyard` and `#islandmorningmv`, plus three that change:
  - a town of the day, rotating through Vineyard Haven, Oak Bluffs, Edgartown, West Tisbury, Chilmark and Aquinnah;
  - a season tag (`#mvwinter` and so on);
  - `#mvsunrise` on calm days, or `#mvweather` on choppy days or when an alert is active.
  The weekend post uses `#mvweekend` in place of the last one.
- **Location tag.** The daily post is tagged with the town of the day when that town has an ID set. Otherwise it uses the Martha's Vineyard ID. To get an ID, open the place's Facebook Page and look under *Page transparency* for the Page ID, then put it in `.env`. If Instagram rejects an ID, the post goes out without a location instead of failing.
- **Alt text.** Feed images get a full plain-text description, which helps screen readers and search. The Instagram API doesn't accept alt text on Stories.
- **Images and captions.** Every image has a "MARTHA'S VINEYARD" line under the wordmark. Captions open with "Good morning from Martha's Vineyard" and close with an Island Morning sign-off.

## Harbor traffic (`ais.py`)

- **Where the data comes from.** Positions are collected over AISStream.io's free WebSocket. Set `AISSTREAM_API_KEY` to the free key you get from aisstream.io. Each run listens for 5 minutes, because docked ships only report about every 3 minutes.
- **Which boats appear.** Only commercial Class A transponders that report a passenger or high-speed-craft ship type show up. The `KNOWN_FLEET` name list is a fallback until a ship's type arrives. Ship types learned on earlier runs are saved in `ais_registry.json`. Private boats never appear.
- **What the Story says.** It is labeled "Positions only · not ferry status" and points people to the Steamship Authority. If no passenger vessels are reporting, nothing is posted.
- **The map.** It is drawn from the GSHHG full-resolution shoreline, which is stored in `assets/sound_coast.json`.

## Island Almanac (`almanac.py`)

There's a card for every day of the year, from `almanac_data/calendar.csv`:

- **57 dated events.** The card shows "On this day in 1883."
- **127 island facts.** These are spread evenly across the year and labeled "Island fact."
- **182 weather-almanac days.** These show Edgartown's NOAA daily records for that date: the warmest, the coldest, and the snowiest or wettest. The data runs from 1946 to the present. If NOAA can't be reached, that day gets an island fact instead.

Every other card also gets a short weather-record line in its caption. Each fact is written in our own words and names its source. Tragedies are left out on purpose.

**Drawings.** `art.py` has 25 line drawings in the brand colors. The island drawing is traced from the real coastline.

**Adding facts.** Add them to `almanac_data/events.py` (`DATED` or `FACTS`), then run `python tools/build_calendar.py`. Each new fact replaces one weather day.

**Image hosting.** The Almanac commits each card to an `images` branch of its own GitHub repository and gives Instagram the raw URL. No Cloudflare is needed, but the repository must be public. Secrets stay private in a public repository.

**Music.** Each Reel uses a 10-second section of one of the songs in `islandmorning/music/`. The songs are Pixabay tracks, used under the Pixabay Content License. The script rotates through the songs by date and picks a different lively section each time. The Sunday recap Reel always uses "Turn The Lights Off" by KATO (`THEME` in `trending.py`), and its Story uses one fixed song from the folder (`RECAP_SONG` in `music.py`), which is also the Reel's backup. To change the music, add or remove files in that folder. If the folder is empty, the script composes an original tune for each day instead.

**Weekly Stories.** `stories.py` makes two series that go out only as Stories: the Weekend Almanac (Fridays, about 5 PM) and Where on Island (Wednesdays, close-up about 9 AM and answer about 5 PM). Their content is in `almanac_data/stories.json`. A series posts only while its `approved` is true. After editing the calendar, `events.py` or `stories.json`, run `python -c "from islandmorning import stories; print(stories.check_all())"`; it should print `[]`. To see one without posting, run the `island-almanac-stories` workflow with a date. The songs in `story_music/` are public domain, from FreePD.com, and no other post uses them.

**Token.** The Almanac posts through `graph.facebook.com` with a system-user token from the Island Almanac business portfolio. The token never expires, and no Facebook Page is needed. If Instagram rejects the location tag or alt text, the post goes out without them.

**Renaming the account.** Set `ALMANAC_BRAND` and `ALMANAC_HANDLE`. The account posts with `ALMANAC_IG_USER_ID` and `ALMANAC_IG_ACCESS_TOKEN`. Until those are set, the almanac is off.

## Behavior notes

- Each command posts at most once per day. Use `--force` to post again.
- An alert Story goes out once per alert episode. NWS updates and extensions don't trigger another Story. If the alert drops out of the feed for less than 3 hours, it isn't treated as new.
- Add `--also-story` to `daily` if you want the morning card shared to Stories as well.
- `state.json` records what has been posted, and `out/` keeps every rendered image and caption.
