"""How upbeat a song is, measured from its 30-second Deezer preview.

Instagram's music list gives only a title and artist, and Deezer's own "bpm"
field is usually 0, so we listen: decode the preview with ffmpeg, find where
notes and drums hit (spectral flux), and read the beat from how that pattern
repeats. Returns tempo (BPM), pulse (0-1, how steady and strong the beat is)
punch (how hard the hits land) and loudness (dB). Any failure returns None and the caller carries on."""
from __future__ import annotations

import json
import logging
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request

import numpy as np

log = logging.getLogger(__name__)
SR, HOP, WIN = 22050, 512, 1024
_cache: dict[tuple[str, str], dict | None] = {}


def _get(url: str, timeout: int = 8) -> bytes:
    """Fetch from Deezer, waiting and retrying when it turns us away for a moment (403/429)."""
    import time
    import urllib.error
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (IslandAlmanac music check)",
                                               "Accept": "application/json"})
    for wait in (2, 6, 15, None):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429) or wait is None:
                raise
            time.sleep(wait)
    raise RuntimeError("unreachable")


def _clean(title: str) -> str:
    return re.sub(r"\s*[\(\[].*?[\)\]]", "", title or "").strip()


def preview_url(artist: str, title: str) -> str | None:
    q = f'artist:"{artist}" track:"{_clean(title)}"'
    data = json.loads(_get("https://api.deezer.com/search/track?limit=5&q=" + urllib.parse.quote(q))).get("data", [])
    if not data:   # looser search
        data = json.loads(_get("https://api.deezer.com/search/track?limit=5&q="
                               + urllib.parse.quote(f"{artist} {_clean(title)}"))).get("data", [])
    a = artist.lower()
    for t in data:
        name = (t.get("artist") or {}).get("name", "").lower()
        if t.get("preview") and (name in a or a in name):
            return t["preview"]
    return None


def analyse(samples: np.ndarray) -> dict:
    n = 1 + max(0, (len(samples) - WIN) // HOP)
    frames = np.stack([samples[i * HOP:i * HOP + WIN] for i in range(n)]) * np.hanning(WIN)
    mag = np.log1p(100 * np.abs(np.fft.rfft(frames, axis=1)))
    flux = np.maximum(0, np.diff(mag, axis=0)).sum(axis=1)
    flux = flux - np.convolve(flux, np.ones(16) / 16, mode="same")      # keep the hits, drop the swell
    flux = np.maximum(flux, 0)
    punch = float(flux.mean() / (mag.mean() * mag.shape[1] * 0.01 + 1e-9))   # how hard the hits land
    flux = flux / (flux.std() + 1e-9)
    ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]
    ac = ac / (ac[0] + 1e-9)
    fps = SR / HOP
    lags = np.arange(int(fps * 60 / 200), int(fps * 60 / 60) + 1)
    bpms = 60 * fps / lags
    prior = np.exp(-0.5 * (np.log2(bpms / 120) / 0.9) ** 2)           # gently favour the usual 80-160 range
    k = int(np.argmax(ac[lags] * prior))
    rms = float(np.sqrt(np.mean(samples ** 2)) + 1e-9)
    return {"bpm": round(float(bpms[k]), 1), "pulse": round(float(ac[lags[k]]), 3),
            "punch": round(punch, 2), "loud_db": round(float(20 * np.log10(rms)), 1)}


def measure(artist: str, title: str) -> dict | None:
    key = (artist, title)
    if key in _cache:
        return _cache[key]
    out = None
    try:
        url = preview_url(artist, title)
        if url:
            with tempfile.NamedTemporaryFile(suffix=".mp3") as f:
                f.write(_get(url, timeout=15))
                f.flush()
                raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f.name, "-ac", "1", "-ar", str(SR),
                                      "-f", "f32le", "-"], capture_output=True, check=True, timeout=60).stdout
            samples = np.frombuffer(raw, dtype=np.float32)
            if len(samples) > SR * 5:
                out = analyse(samples)
    except Exception as e:  # noqa: BLE001
        log.info("tempo check failed for %s - %s: %s", artist, title, e)
    _cache[key] = out
    return out
