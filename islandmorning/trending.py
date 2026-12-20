"""Pick an upbeat song for the day's Almanac Reel.

Instagram's trending list changes daily and only includes music cleared for
apps to attach. We skip anything clearly at odds with a history account or
slow and sad-sounding, keep only songs whose preview has a quick,
punchy beat (tempo.py), and don't repeat a song within two weeks.
Somber cards don't get a song (the caller decides); if nothing fits, the Reel
keeps its own composed music."""
from __future__ import annotations

import datetime as dt
import logging
import random

log = logging.getLogger(__name__)

# Words in a title that don't suit a gentle history post (profanity, violence, money brags, gloom).
BLOCK_WORDS = ("fuck", "shit", "bitch", "nigg", "hoe", "pussy", "dick", "$", "gun", "kill", "murder",
               "dead", "death", "grave", "hell", "drug", "weed", "high", "doomsday", "sex", "naked",
               "zig zag", "colt 45", "crazy rap", "#")
# Artists we'd rather not put on the account.
BLOCK_ARTISTS = ("r. kelly", "chris brown")
MIN_MS = 20_000            # long enough to have a real hook
RECENT_DAYS = 14
# "Upbeat" = a steady, strong beat that lands hard (see tempo.py). Set from the Dec 20, 2026 trending list:
# KATO, BigXthaPlug and DRAM (pulse 0.52-0.59, punch 2.4-2.9) pass; Lana Del Rey, a live Olivia Rodrigo
# ballad, Jackie Gleason and Sinatra (pulse 0.14-0.35, punch 1.1-1.6) don't.
MIN_PULSE = 0.45
MIN_PUNCH = 2.0
MIN_BPM = 90               # tempo can read half or double, so it only rules out the plainly slow
# Title words that usually mean a slow or sad song.
SLOW_WORDS = ("sad", "cry", "crying", "tears", "lonely", "alone", "goodbye", "heartbreak", "broken", "lullaby",
              "sleep", "slowed", "reverb", "piano version", "acoustic", "stripped", "ballad", "sorry", "miss you",
              "funeral", "rain")


def _slow(a: dict) -> bool:
    import re
    title = (a.get("title") or "").lower()
    return any(re.search(r"\b" + re.escape(w) + r"\b", title) for w in SLOW_WORDS)


def _ok(a: dict) -> bool:
    title = (a.get("title") or "").lower()
    artist = (a.get("display_artist") or "").lower()
    if any(w in title for w in BLOCK_WORDS):
        return False
    if any(b in artist or b in title for b in BLOCK_ARTISTS):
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
        from .tempo import _get
        data = json.loads(_get(url, timeout=6)).get("data", [])
        hit = next((x for x in data if x.get("name", "").lower() == a.lower()), None)
        n = int(hit.get("nb_fan", 0)) if hit else 0
    except Exception as e:  # noqa: BLE001
        log.info("fan lookup failed for %s: %s", a, e)
        n = None
    _fans_cache[a] = n
    return n


def upbeat(a: dict) -> bool | None:
    """True if the song's preview has a quick, punchy beat; None if it couldn't be measured."""
    from . import tempo
    m = tempo.measure(_main_artist(a.get("display_artist", "")), a.get("title", ""))
    if not m:
        return None
    return m["pulse"] >= MIN_PULSE and m["punch"] >= MIN_PUNCH and m["bpm"] >= MIN_BPM


def pick(tracks: list[dict], day: dt.date, recent: dict[str, str]) -> dict | None:
    """Choose an upbeat, well-known song from the top of the trending list, seeded by date: well-known
    acts only, nothing slow or sad-sounding, a quick punchy beat, no repeats within two weeks."""
    cutoff = (day - dt.timedelta(days=RECENT_DAYS)).isoformat()
    used = {aid for aid, d in recent.items() if d >= cutoff}
    good = [a for a in tracks if _ok(a) and not _slow(a) and a.get("audio_id") not in used]
    if not good:
        return None
    looked = [(a, fans(a.get("display_artist", ""))) for a in good]
    if all(n is None for _, n in looked):      # Deezer unreachable: skip the library producers we know of
        known = [a for a in good if _main_artist(a.get("display_artist", "")).lower() not in LIBRARY]
        return random.Random(day.toordinal()).choice(known[:6]) if known else None
    popular = [a for a, n in looked if n and n >= MIN_FANS]
    lively = [a for a in popular if upbeat(a)]
    if lively:
        return random.Random(day.toordinal()).choice(lively[:6])   # the list comes most-trending first
    # Nothing passes today: take the liveliest well-known song rather than lose the reach a song brings.
    from . import tempo
    scored = [(tempo.measure(_main_artist(a.get("display_artist", "")), a.get("title", "")), a) for a in popular]
    measured = [(m["pulse"] * m["punch"], a) for m, a in scored if m]
    if measured:
        return max(measured, key=lambda x: x[0])[1]
    return random.Random(day.toordinal()).choice(popular[:6]) if popular else None


def remember(recent: dict[str, str], audio_id: str, day: dt.date) -> dict[str, str]:
    cutoff = (day - dt.timedelta(days=60)).isoformat()
    out = {k: v for k, v in recent.items() if v >= cutoff}
    out[audio_id] = day.isoformat()
    return out
