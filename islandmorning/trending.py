"""Pick a trending song for the day's Almanac Reel.

Instagram's trending list changes daily and only includes music cleared for
apps to attach. We skip anything clearly at odds with a history account and
don't repeat a song within two weeks; if nothing fits, the Reel keeps its own
composed music."""
from __future__ import annotations

import datetime as dt
import logging
import random

log = logging.getLogger(__name__)

# Words in a title that don't suit a gentle history post (profanity, violence, money brags, gloom).
BLOCK_WORDS = ("fuck", "shit", "bitch", "nigg", "hoe", "pussy", "dick", "$", "gun", "kill", "murder",
               "dead", "death", "grave", "hell", "drug", "weed", "high", "doomsday", "sex", "naked")
# Artists we'd rather not put on the account.
BLOCK_ARTISTS = ("r. kelly", "chris brown")
MIN_MS = 20_000            # long enough to have a real hook
RECENT_DAYS = 14


def _ok(a: dict) -> bool:
    title = (a.get("title") or "").lower()
    artist = (a.get("display_artist") or "").lower()
    if any(w in title for w in BLOCK_WORDS):
        return False
    if any(b in artist or b in title for b in BLOCK_ARTISTS):
        return False
    return (a.get("duration_in_ms") or 0) >= MIN_MS


def pick(tracks: list[dict], day: dt.date, recent: dict[str, str]) -> dict | None:
    """Choose from the top of the trending list, seeded by date, skipping recent repeats."""
    cutoff = (day - dt.timedelta(days=RECENT_DAYS)).isoformat()
    used = {aid for aid, d in recent.items() if d >= cutoff}
    good = [a for a in tracks if _ok(a) and a.get("audio_id") not in used]
    if not good:
        return None
    top = good[:10]          # the list comes most-trending first
    return random.Random(day.toordinal()).choice(top)


def remember(recent: dict[str, str], audio_id: str, day: dt.date) -> dict[str, str]:
    cutoff = (day - dt.timedelta(days=60)).isoformat()
    out = {k: v for k, v in recent.items() if v >= cutoff}
    out[audio_id] = day.isoformat()
    return out
