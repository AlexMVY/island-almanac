"""Pick an upbeat song for the day's Almanac Reel.

Instagram's trending list changes daily and only includes music cleared for
apps to attach. We skip anything clearly at odds with a history account or
slow and sad-sounding, mix in a few upbeat songs from almanac_data/music_prefs.json
found in Instagram's music library, and don't repeat a song within two weeks.
Somber cards don't get a song (the caller decides); if nothing fits, the Reel
keeps its own composed music."""
from __future__ import annotations

import datetime as dt
import json
import logging
import random
from pathlib import Path

log = logging.getLogger(__name__)

# Words in a title that don't suit a gentle history post (profanity, violence, money brags, gloom).
BLOCK_WORDS = ("fuck", "shit", "bitch", "nigg", "hoe", "pussy", "dick", "$", "gun", "kill", "murder",
               "dead", "death", "grave", "hell", "drug", "weed", "high", "doomsday", "sex", "naked",
               "zig zag", "colt 45", "crazy rap", "#")
# Artists we'd rather not put on the account.
BLOCK_ARTISTS = ("r. kelly", "chris brown")
MIN_MS = 20_000            # long enough to have a real hook
RECENT_DAYS = 14
PREFS_PATH = Path(__file__).resolve().parent / "almanac_data" / "music_prefs.json"
TRENDING_SHARE = 4         # how many top trending songs go in the daily draw
UPBEAT_SHARE = 3           # how many upbeat-list songs go in the daily draw
UPBEAT_TRIES = 6           # searches per day at most


def prefs() -> dict:
    try:
        return json.loads(PREFS_PATH.read_text())
    except Exception as e:  # noqa: BLE001 - preferences are optional
        log.warning("music preferences unreadable (%s); using defaults", e)
        return {}


def _slow(a: dict, p: dict) -> bool:
    import re
    title = (a.get("title") or "").lower()
    return any(re.search(r"\b" + re.escape(w) + r"\b", title) for w in p.get("slow_title_words", ()))


def _ok(a: dict) -> bool:
    title = (a.get("title") or "").lower()
    artist = (a.get("display_artist") or "").lower()
    if any(w in title for w in BLOCK_WORDS):
        return False
    blocked = BLOCK_ARTISTS + tuple(x.lower() for x in prefs().get("block_artists", ()))
    if any(b in artist or b in title for b in blocked):
        return False
    return (a.get("duration_in_ms") or 0) >= MIN_MS


# Instagram's "trending" list mixes real hits with production-library tracks that sound like
# stock music. It gives no popularity figure, so we look each artist up on Deezer's public
# API and keep the ones with a real following.
# Production-library acts seen in the list (a fallback for when Deezer can't be reached).
LIBRARY = {"peaceful reveries", "myuu", "noctura band", "burden ghost", "winterbell", "cleffy", "mrg", "frenk",
           "jasmine", "bbox", "volo", "alex blue", "prod goona", "ayhan music", "yanki jm"}
MIN_FANS = 20_000      # well-known acts sit far above this; library producers far below (most under 5k)
_fans_cache: dict[str, int | None] = {}


def _main_artist(name: str) -> str:
    import re
    return re.split(r",| & | feat\.| ft\.| x ", name or "", maxsplit=1, flags=re.I)[0].strip()


def fans(artist: str) -> int | None:
    """Deezer fan count for an artist (exact-name match), or None if the lookup fails."""
    import json
    import urllib.parse
    import urllib.request
    a = _main_artist(artist)
    if a in _fans_cache:
        return _fans_cache[a]
    try:
        url = "https://api.deezer.com/search/artist?limit=5&q=" + urllib.parse.quote(a)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (IslandAlmanac music check)",
                                                   "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=6) as r:
            data = json.load(r).get("data", [])
        hit = next((x for x in data if x.get("name", "").lower() == a.lower()), None)
        n = int(hit.get("nb_fan", 0)) if hit else 0
    except Exception as e:  # noqa: BLE001
        log.info("fan lookup failed for %s: %s", a, e)
        n = None
    _fans_cache[a] = n
    return n


def _norm(x: str) -> str:
    import re
    x = re.sub(r"\b(and|the)\b|&", " ", (x or "").lower())
    return re.sub(r"[^a-z0-9]+", "", x)


def upbeat(search, day: dt.date, used: set[str], p: dict) -> list[dict]:
    """Songs from the preferences' upbeat list that Instagram's library has, rotated by date."""
    songs = p.get("upbeat", [])
    if not songs or search is None:
        return []
    start = day.toordinal() % len(songs)
    found: list[dict] = []
    for title, artist in (songs[(start + i) % len(songs)] for i in range(min(UPBEAT_TRIES, len(songs)))):
        try:
            hits = search(f"{title} {artist}")
        except Exception as e:  # noqa: BLE001
            log.info("music search failed for %s: %s", title, e)
            continue
        for h in hits:
            if (_norm(h.get("title")).startswith(_norm(title)) and _norm(_main_artist(artist)) in _norm(h.get("display_artist"))
                    and _ok(h) and h.get("audio_id") not in used):
                found.append(h)
                break
        if len(found) >= UPBEAT_SHARE:
            break
    return found


def pick(tracks: list[dict], day: dt.date, recent: dict[str, str], search=None) -> dict | None:
    """Choose an upbeat song: the top of the trending list (well-known acts only, nothing slow or
    sad-sounding) mixed with a few songs from the upbeat list, seeded by date, skipping recent repeats."""
    p = prefs()
    cutoff = (day - dt.timedelta(days=RECENT_DAYS)).isoformat()
    used = {aid for aid, d in recent.items() if d >= cutoff}
    good = [a for a in tracks if _ok(a) and not _slow(a, p) and a.get("audio_id") not in used]
    trend: list[dict] = []
    if good:
        looked = [(a, fans(a.get("display_artist", ""))) for a in good]
        if all(n is None for _, n in looked):      # Deezer unreachable: skip the library producers we know of
            trend = [a for a in good if _main_artist(a.get("display_artist", "")).lower() not in LIBRARY]
        else:
            trend = [a for a, n in looked if n and n >= MIN_FANS]
    pool = trend[:TRENDING_SHARE]                    # the list comes most-trending first
    seen = {a.get("audio_id") for a in pool}
    pool += [a for a in upbeat(search, day, used | seen, p) if a.get("audio_id") not in seen]
    if not pool:
        return None
    return random.Random(day.toordinal()).choice(pool)


def remember(recent: dict[str, str], audio_id: str, day: dt.date) -> dict[str, str]:
    cutoff = (day - dt.timedelta(days=60)).isoformat()
    out = {k: v for k, v in recent.items() if v >= cutoff}
    out[audio_id] = day.isoformat()
    return out
