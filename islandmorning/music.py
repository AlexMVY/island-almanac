"""Original background music for Island Almanac Reels, composed in code.

Every track is generated from a seed: a gentle island-style instrumental with
marimba arpeggios, a warm pad, a soft bass and an ocean-wave bed. Nothing is
sampled or copied, so there is nothing for Instagram to flag. The seed for a
date is fixed, so the same day always gets the same tune, and neighbouring days
differ in key, tempo, progression and pattern.

To use your own tracks instead, drop royalty-free .mp3/.wav/.m4a files into
islandmorning/music/ and they are rotated by date in place of the generated ones.
"""
from __future__ import annotations

import datetime as dt
import wave
from pathlib import Path

import numpy as np

SR = 44100
MUSIC_DIR = Path(__file__).resolve().parent / "music"

# major-key scale degrees (semitones) and pentatonic subset used for melodies
MAJOR = [0, 2, 4, 5, 7, 9, 11]
PENTA = [0, 2, 4, 7, 9]
PROGRESSIONS = [  # scale-degree roots (0-based) of each bar's chord
    [0, 5, 3, 4],   # I  vi IV V
    [0, 3, 0, 4],   # I  IV I  V
    [0, 4, 5, 3],   # I  V  vi IV
    [3, 0, 4, 0],   # IV I  V  I
    [0, 2, 3, 4],   # I  iii IV V
    [5, 3, 0, 4],   # vi IV I  V
]
KEYS = {"C": 60, "D": 62, "Eb": 63, "F": 65, "G": 67, "A": 69, "Bb": 70}


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t / decay)


def _marimba(freq: float, dur: float, vel: float) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    tone = (np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t * 18)
            + 0.08 * np.sin(2 * np.pi * freq * 9.9 * t) * np.exp(-t * 40))
    return vel * tone * _env(n, 0.003, 0.35)


def _pad(freqs: list[float], dur: float) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0.0, 0.12):                  # gentle chorus
            ff = f * 2 ** (det / 12)
            out += np.sin(2 * np.pi * ff * t) + 0.18 * np.sin(2 * np.pi * 2 * ff * t)
    swell = np.minimum(1, t / 0.9) * np.minimum(1, (dur - t) / 0.6).clip(0, 1)
    return out * swell / (len(freqs) * 3)


def _bass(freq: float, dur: float) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * 2 * freq * t)) * _env(n, 0.01, 0.6)


def _ocean(n: int, rng: np.random.Generator) -> np.ndarray:
    """Brown-ish noise, low-passed, with slow swells like waves on a beach."""
    white = rng.standard_normal(n)
    brown = np.cumsum(white)
    brown -= np.convolve(brown, np.ones(4410) / 4410, mode="same")    # remove drift
    k = np.exp(-np.arange(400) / 80.0)
    soft = np.convolve(brown, k / k.sum(), mode="same")
    t = np.arange(n) / SR
    period = rng.uniform(5.5, 8.0)
    swell = 0.35 + 0.65 * (0.5 - 0.5 * np.cos(2 * np.pi * t / period)) ** 2
    out = soft * swell
    return out / (np.abs(out).max() + 1e-9)


def _reverb(x: np.ndarray, rng: np.random.Generator, seconds: float = 1.8, mix: float = 0.22) -> np.ndarray:
    n = int(SR * seconds)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * seconds / 5))
    ir /= np.sqrt((ir ** 2).sum())
    wet = np.fft.irfft(np.fft.rfft(x, len(x) + n) * np.fft.rfft(ir, len(x) + n))[: len(x)]
    return (1 - mix) * x + mix * wet


def compose(seed: int, seconds: float = 12.0) -> np.ndarray:
    """Return a mono float32 track of the given length in [-1, 1]."""
    rng = np.random.default_rng(seed)
    key = list(KEYS.values())[seed % len(KEYS)]
    bpm = int(rng.choice([84, 88, 92, 96, 100, 104]))
    beat = 60 / bpm
    bar = beat * 4
    prog = PROGRESSIONS[int(rng.integers(len(PROGRESSIONS)))]
    pattern = rng.choice([[0, 2, 4, 2, 5, 4, 2, 4], [0, 4, 2, 4, 0, 5, 4, 2],
                          [2, 0, 4, 2, 6, 4, 2, 0], [0, 2, 4, 6, 4, 2, 4, 2]])
    n = int(SR * seconds)
    out = np.zeros(n + SR * 2)

    def place(sig, at, gain):
        i = int(at * SR)
        if i >= len(out):
            return
        j = min(i + len(sig), len(out))
        out[i:j] += gain * sig[: j - i]

    bars = int(np.ceil(seconds / bar)) + 1
    for b in range(bars):
        root_deg = prog[b % len(prog)]
        root = key + MAJOR[root_deg] - 12
        triad = [root + MAJOR[(root_deg + k) % 7] - MAJOR[root_deg] + (12 if (root_deg + k) >= 7 else 0)
                 for k in (0, 2, 4)]
        t0 = b * bar
        place(_pad([_hz(m) for m in triad], bar + 0.4), t0, 0.32)
        place(_bass(_hz(root - 12), beat * 2), t0, 0.45)
        place(_bass(_hz(root - 12 + 7), beat * 2), t0 + beat * 2, 0.3)
        # marimba: eighth-note arpeggio on chord tones + a pentatonic flourish now and then
        chord_tones = triad + [triad[0] + 12, triad[1] + 12, triad[2] + 12, triad[0] + 24]
        for s, idx in enumerate(pattern):
            if rng.random() < 0.12:
                continue                                        # breathe: skip a note
            note = chord_tones[idx % len(chord_tones)] + 12
            if rng.random() < 0.15:
                note = key + 12 + PENTA[int(rng.integers(len(PENTA)))]
            while note > 86:                                   # keep the marimba mellow (≈ C4–D6)
                note -= 12
            while note < 60:
                note += 12
            swing = 0.03 * beat if s % 2 else 0.0
            vel = 0.55 + 0.25 * rng.random() + (0.15 if s % 4 == 0 else 0)
            place(_marimba(_hz(note), beat * 1.6, vel), t0 + s * beat / 2 + swing, 0.3)

    music = _reverb(out[:n], rng)
    ocean = _ocean(n, rng)
    mix = 0.85 * music / (np.abs(music).max() + 1e-9) + 0.18 * ocean
    t = np.arange(n) / SR
    fade = np.minimum(1, t / 0.8) * np.minimum(1, (seconds - t) / 1.6).clip(0, 1)
    mix *= fade
    return (0.8 * mix / (np.abs(mix).max() + 1e-9)).astype(np.float32)


def write_wav(samples: np.ndarray, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    stereo = np.repeat(pcm[:, None], 2, axis=1)                # Instagram prefers stereo
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())
    return path


def excerpt(src: Path, day: dt.date, seconds: float, out: Path, start: float | None = None) -> Path:
    """Cut a lively `seconds`-long section from a song: skip quiet intros, vary the spot by date.
    With `start`, cut from that second of the song instead."""
    import subprocess
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "s16le", "-ac", "2", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    x = np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(np.float32) / 32768
    need = int(seconds * SR)
    if start is not None:
        clip = x[int(start * SR): int(start * SR) + need]
    elif len(x) <= need:
        clip = x
    else:
        hop = SR // 2
        energy = np.sqrt((x.mean(axis=1) ** 2)[: len(x) // hop * hop].reshape(-1, hop).mean(axis=1))
        span = int(seconds * 2)
        windows = np.convolve(energy, np.ones(span) / span, mode="valid")    # avg loudness per start
        starts = np.nonzero(windows >= 0.85 * windows.max())[0]                # the strong sections
        starts = starts[starts * hop + need <= len(x)]
        pick = starts[day.toordinal() % len(starts)] if len(starts) else int(np.argmax(windows))
        clip = x[pick * hop: pick * hop + need]
    t = np.arange(len(clip)) / SR
    fade = (np.minimum(1, t / 0.4) * np.minimum(1, (t[-1] - t) / 1.5).clip(0, 1))[:, None]
    clip = clip * fade
    clip = 0.8 * clip / (np.abs(clip).max() + 1e-9)
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(clip, -1, 1) * 32767).astype("<i2").tobytes())
    return out


# The Sunday recap's own music, the same every week (Alex, Dec 25 2026): it plays on the Story, and on the Reel
# when trending.theme() can't be had. At 100 BPM the slides, 3 s apart, all change on the beat, and starting
# here the song picks up as the first day's card slides in.
RECAP_SONG, RECAP_START = "sigmamusicart-summer-background-music-310177.mp3", 15.61


def recap_track(day: dt.date, out_dir: Path, seconds: float) -> Path:
    src = MUSIC_DIR / RECAP_SONG
    if not src.exists():
        return track_for(day, out_dir, seconds)
    return excerpt(src, day, seconds, out_dir / f"music-{day:%m%d}.wav", start=RECAP_START)


def track_for(day: dt.date, out_dir: Path, seconds: float = 12.0) -> Path:
    """A section of one of your songs in music/ (rotated by date), else a generated tune."""
    own = sorted(p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".aac"))
    if own:
        src = own[day.toordinal() % len(own)]
        return excerpt(src, day, seconds, out_dir / f"music-{day:%m%d}.wav")
    return write_wav(compose(day.toordinal(), seconds), out_dir / f"music-{day:%m%d}.wav")
