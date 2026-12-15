"""Stage: sound. voice.mp3 + scene timings -> jobs/<id>/mix.wav (voice + sound effects + optional music).

Sound effects are generated in code (free, no licences): a low "thump" under the hook, a whoosh on every
scene change, a soft ding when the last (takeaway) scene lands - and with the animated renderer: key clicks,
Run-button clicks, phone buzzes for alerts, error beeps and a marker scribble, all on the timeline's cues. Prefer a real sample? Drop
assets/sfx/<name>.wav (or .mp3) - thump, whoosh, ding, click, buzz, error, scribble - and it replaces the generated one.

Music is optional: put any .mp3 in assets/music/ (YouTube Audio Library / Pixabay are free). Each script
gets one track (picked by its id, so re-renders sound the same), looped, faded, and ducked under the voice.

How much: DEVSHORTS_SFX=subtle (default) | full | off   in .env

Run on its own:  python -m src.sound py-decorators-001
Preview the effects alone:  python -m src.sound --preview   -> jobs/_sfx_preview.wav
"""
import json
import os
import subprocess
import sys
import wave
import zlib
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from dotenv import load_dotenv

from src.job_queue import get_script, job_dir
from src.settings import renderer, sfx_mode

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
SFX_DIR = ROOT / "assets" / "sfx"
MUSIC_DIR = ROOT / "assets" / "music"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000
TAIL = 0.6            # keep in sync with assemble.TAIL

LEVELS = {            # peak level of each effect relative to full scale - voice stays king
    "thump": 0.45,
    "whoosh": 0.22,
    "whoosh1": 0.22,
    "whoosh2": 0.22,
    "ding": 0.20,
    "click": 0.12,
    "buzz": 0.30,
    "error": 0.22,
    "scribble": 0.10,
    "tick": 0.16,
}
MUSIC_LEVEL = 0.10    # music bed while nobody is talking...
MUSIC_DUCKED = 0.045  # ...and while the voice is speaking
WHOOSH_LEAD = 0.18    # whoosh starts a little before the cut so it peaks on it
MAX_CLICKS_PER_SEC = 24  # fast typing: thin the clicks so it sounds like keys, not a buzz

rng = np.random.default_rng(1)  # fixed seed: same video -> same sounds


# ---------- generated effects ----------

def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-np.maximum(t - attack, 0) / decay)


def _thump() -> np.ndarray:
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    freq = 38 + 50 * np.exp(-t / 0.06)                 # pitch drops fast: "boom"
    body = np.sin(2 * np.pi * np.cumsum(freq) / SR)
    click = rng.normal(0, 1, n) * np.exp(-t / 0.004)   # tiny transient so it's heard on phone speakers
    return body * _env(n, 0.004, 0.18) + 0.25 * click


def _whoosh(dur: float = 0.55, top: float = 5200, seed: int = 1) -> np.ndarray:
    noise_rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = noise_rng.normal(0, 1, n)
    out, y = np.zeros(n), 0.0
    cutoff = 400 + top * np.sin(np.pi * t / t[-1]) ** 2    # filter sweeps up then down
    alpha = 1 - np.exp(-2 * np.pi * cutoff / SR)
    for i in range(n):                                    # one-pole low-pass, swept
        y += alpha[i] * (noise[i] - y)
        out[i] = y
    out -= np.convolve(out, np.ones(64) / 64, mode="same")  # drop the rumble
    return out * np.sin(np.pi * t / t[-1]) ** 2


def _ding() -> np.ndarray:
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    tone = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1318.5, 1.0), (1975.5, 0.45), (2637.0, 0.2)))
    return tone * _env(n, 0.003, 0.35)


def _click() -> np.ndarray:
    n = int(0.035 * SR)
    t = np.arange(n) / SR
    tick = rng.normal(0, 1, n) * np.exp(-t / 0.0025)
    knock = np.sin(2 * np.pi * 1900 * t) * np.exp(-t / 0.006)
    return tick + 0.6 * knock


def _buzz() -> np.ndarray:
    """Phone vibrating on a desk: two short rattly pulses."""
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    motor = np.sign(np.sin(2 * np.pi * 165 * t)) * 0.6 + np.sin(2 * np.pi * 330 * t) * 0.4
    gate = ((t % 0.4) < 0.26).astype(float)
    smooth = np.convolve(gate, np.ones(240) / 240, mode="same")
    return motor * smooth * (1 + 0.15 * rng.normal(0, 1, n))


def _error() -> np.ndarray:
    """Two quick low descending beeps - something just broke."""
    out = []
    for f, d in ((440, 0.11), (294, 0.16)):
        n = int(d * SR)
        t = np.arange(n) / SR
        out.append(np.sign(np.sin(2 * np.pi * f * t)) * 0.5 * _env(n, 0.003, d / 2))
        out.append(np.zeros(int(0.03 * SR)))
    return np.concatenate(out)


def _scribble() -> np.ndarray:
    """Marker on a whiteboard: band-passed noise with a scratchy wobble."""
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    hp = noise - np.convolve(noise, np.ones(12) / 12, mode="same")
    wobble = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 7 * t))
    return hp * wobble * np.sin(np.pi * t / t[-1])


def _tick() -> np.ndarray:
    """Clock tick for countdowns: a short wooden knock."""
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1250 * t) * 0.7 + np.sin(2 * np.pi * 2500 * t) * 0.3) * np.exp(-t / 0.012)


GENERATORS = {"thump": _thump, "whoosh": _whoosh, "ding": _ding, "click": _click,
              # three slightly different whooshes, used in turn, so cuts never sound copy-pasted
              "whoosh1": lambda: _whoosh(0.45, 3800, 2), "whoosh2": lambda: _whoosh(0.62, 2900, 3),
              "buzz": _buzz, "error": _error, "scribble": _scribble, "tick": _tick}


# ---------- audio io ----------

def decode(path: Path) -> np.ndarray:
    """Any audio file -> mono float32 at SR."""
    raw = subprocess.run([FFMPEG, "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SR)
        out.writeframes(pcm.tobytes())


_cache: dict[str, np.ndarray] = {}


def sfx(name: str) -> np.ndarray:
    """A sample from assets/sfx if you dropped one in, else the generated one. Peak-normalised to LEVELS."""
    if name not in _cache:
        custom = next(iter(sorted(SFX_DIR.glob(f"{name}.*"))), None) if SFX_DIR.exists() else None
        if custom is None and name.startswith("whoosh") and SFX_DIR.exists():
            custom = next(iter(sorted(SFX_DIR.glob("whoosh.*"))), None)   # your whoosh.wav covers all variants
        audio = decode(custom) if custom else GENERATORS[name]()
        _cache[name] = (audio / max(float(np.abs(audio).max()), 1e-6) * LEVELS[name]).astype(np.float32)
    return _cache[name]


def place(track: np.ndarray, clip: np.ndarray, at: float) -> None:
    i = max(int(at * SR), 0)
    j = min(i + len(clip), len(track))
    if j > i:
        track[i:j] += clip[: j - i]


# ---------- music ----------

def music_bed(script_id: str, voice: np.ndarray, length: int) -> np.ndarray | None:
    tracks = sorted(p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg"}) \
        if MUSIC_DIR.exists() else []
    if not tracks:
        return None
    pick = tracks[zlib.crc32(script_id.encode()) % len(tracks)]
    music = decode(pick)
    music = np.tile(music, int(np.ceil(length / max(len(music), 1))))[:length]
    music = music / max(float(np.abs(music).max()), 1e-6)

    # ducking: follow the voice's loudness (smoothed ~150 ms) and dip the music while it talks
    win = int(0.15 * SR)
    loud = np.convolve(np.abs(np.pad(voice, (0, length - len(voice)))), np.ones(win) / win, mode="same")
    talking = np.clip(loud / (np.percentile(loud, 90) * 0.35 + 1e-6), 0, 1)
    gain = MUSIC_LEVEL - (MUSIC_LEVEL - MUSIC_DUCKED) * talking

    fade = np.ones(length)
    fi, fo = int(0.8 * SR), int(1.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    print(f"sound: music '{pick.name}'")
    return (music * gain * fade).astype(np.float32)


# ---------- stage ----------

def cue_times(script_id: str) -> tuple[float, list[float]]:
    """(hook end, scene start times) - the same timeline the video uses."""
    from src.assemble import hook_end, scene_starts
    script = get_script(script_id)
    words = json.loads((job_dir(script_id) / "words.json").read_text(encoding="utf-8"))
    t_hook = hook_end(script, words)
    return t_hook, scene_starts(script, words, t_hook)


def typing_clicks(script_id: str) -> list[float]:
    if renderer() != "remotion":
        return []
    from src import timeline
    times, kept = timeline.click_times(script_id, timeline.build(script_id)), []
    for t in times:
        if not kept or t - kept[-1] >= 1 / MAX_CLICKS_PER_SEC:
            kept.append(t)
    return kept


def animation_cues(script_id: str) -> list[tuple[str, float]]:
    if renderer() != "remotion":
        return []
    from src import timeline
    return timeline.sfx_cues(timeline.build(script_id))


# how loud each kind of sound is per mode, relative to LEVELS (voice is never touched)
MODES = {
    "subtle": {"thump": 0.6, "whoosh": 0.45, "ding": 0.6, "click": 0.7, "cue": 0.6, "whoosh_gap": 6.0},
    "full":   {"thump": 1.0, "whoosh": 1.0, "ding": 1.0, "click": 1.0, "cue": 1.0, "whoosh_gap": 0.0},
}


def run(script_id: str) -> None:
    out = job_dir(script_id)
    voice = decode(out / "voice.mp3")
    length = len(voice) + int(TAIL * SR)
    fx = np.zeros(length, dtype=np.float32)
    mode = sfx_mode()

    whooshes = clicks = cues = []
    _, starts = cue_times(script_id)
    if mode != "off":
        m = MODES[mode]
        place(fx, sfx("thump") * m["thump"], 0.0)
        whooshes, last = [], -99.0
        cuts = starts[1:] if renderer() == "remotion" else starts   # animated: hook flows into scene 1, no cut
        for t in cuts:                                 # cuts - but not one every few seconds
            if t - last >= m["whoosh_gap"]:
                whooshes.append(t)
                last = t
        for k, t in enumerate(whooshes):
            place(fx, sfx(("whoosh", "whoosh1", "whoosh2")[k % 3]) * m["whoosh"], t - WHOOSH_LEAD)
        if len(starts) > 1:
            place(fx, sfx("ding") * m["ding"], starts[-1] + 0.05)    # takeaway lands
        clicks = typing_clicks(script_id)              # only the animated renderer types code on screen
        for t in clicks:
            place(fx, sfx("click") * rng.uniform(0.6, 1.0) * m["click"], t)
        cues = animation_cues(script_id)               # run-button clicks, alert buzzes, errors, scribbles
        for name, t in cues:
            place(fx, sfx(name) * m["cue"], t)

    mix = np.pad(voice, (0, length - len(voice))) + fx
    bed = music_bed(script_id, voice, length)
    if bed is not None:
        mix += bed
    peak = float(np.abs(mix).max())
    if peak > 0.98:                                    # safety: never clip
        mix *= 0.98 / peak
    write_wav(out / "mix.wav", mix)
    print(f"sound [{mode}]: {len(whooshes)} whoosh, {len(clicks)} key clicks, {len(cues)} cues, "
          f"music={'yes' if bed is not None else 'no (add .mp3 to assets/music)'} -> {out / 'mix.wav'}")


def preview() -> Path:
    """All effects one after another, so you can judge them without rendering a video."""
    track = np.zeros(int(6 * SR), dtype=np.float32)
    place(track, sfx("thump"), 0.2)
    place(track, sfx("whoosh"), 1.4)
    place(track, sfx("whoosh"), 2.3)
    for k in range(10):
        place(track, sfx("click"), 3.3 + k * 0.09 + (0.03 if k % 3 == 0 else 0))
    place(track, sfx("ding"), 4.6)
    path = ROOT / "jobs" / "_sfx_preview.wav"
    path.parent.mkdir(exist_ok=True)
    write_wav(path, track)
    return path


if __name__ == "__main__":
    if sys.argv[1:] == ["--preview"]:
        print(f"listen: {preview()}")
    elif len(sys.argv) == 2:
        run(sys.argv[1])
    else:
        sys.exit("usage: python -m src.sound <script_id>   |   python -m src.sound --preview")
