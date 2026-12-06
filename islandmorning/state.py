"""Tiny JSON state file: what's been posted, so reruns don't double-post."""
import json

from . import config as C


def load() -> dict:
    try:
        return json.loads(C.STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {"posted": {}, "alert_events": {}}


def save(s: dict) -> None:
    C.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = C.STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2, default=str))
    tmp.replace(C.STATE_FILE)
