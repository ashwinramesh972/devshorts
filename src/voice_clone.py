"""Stage: voice (clone engine). Same outputs as src/voice.py - jobs/<id>/voice.mp3 + words.json -
but spoken in YOUR voice, cloned from assets/voice/voice_ref.* with Chatterbox (MIT, runs locally, free).

One-time setup:  bash setup_voice_clone.sh
Use it for every render:   put DEVSHORTS_VOICE=clone in .env   (edge-tts stays the default)
Try it on one script:      python -m src.voice_clone <script_id>
Quick test sentence:       python -m src.voice_clone --sample "It's one in the morning and prod is down."
Compare voices by ear:     python -m src.voice_clone --compare   (every recording x turbo/standard -> jobs/_voice_compare)
Pick in .env:              DEVSHORTS_VOICE_REF=voice_ref_take2.m4a  DEVSHORTS_CLONE_MODEL=standard
                           DEVSHORTS_CLONE_EXAGGERATION=0.65  DEVSHORTS_VOICE_POLISH=on|off
Pacing:                    DEVSHORTS_CLONE_CFG=0.5 (lower = slower, more deliberate)  DEVSHORTS_VOICE_SPEED=1.05

Pauses and human sounds: see src/speech.py ([pause], ..., [chuckle]).
Word timings: we generate one sentence at a time, so each sentence's start/end is exact; words inside a
sentence are spread by length. Captions therefore always show the script's real words (no "sequel" for SQL).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from dotenv import load_dotenv

from src import speech
from src.job_queue import get_script, job_dir
from src.visuals import get_scenes

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
VOICE_DIR = ROOT / "assets" / "voice"
WORKER = ROOT / "src" / "clone_worker.py"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

MODEL = os.getenv("DEVSHORTS_CLONE_MODEL", "turbo")   # turbo = faster on CPU; "standard" = original model
PACE = float(os.getenv("DEVSHORTS_CLONE_PACE", "1.0"))  # scales every pause: 1.3 = more relaxed, 0.8 = snappier
EXAGGERATION = float(os.getenv("DEVSHORTS_CLONE_EXAGGERATION", "0.5"))  # standard model only: 0.3 calm .. 0.8 lively
CFG = float(os.getenv("DEVSHORTS_CLONE_CFG", "0.5"))   # standard model: lower = slower/more deliberate, 0.5 natural
SPEED = float(os.getenv("DEVSHORTS_VOICE_SPEED", "1.05"))  # final tempo, pitch unchanged (1.05 = 5% faster)
REF_NAME = os.getenv("DEVSHORTS_VOICE_REF", "")        # which recording in assets/voice/ (default: voice_ref.*)
POLISH = os.getenv("DEVSHORTS_VOICE_POLISH", "on").lower() != "off"
# studio-style chain: cut rumble, less boxiness, a little clarity, even out volume, soften "s", YouTube loudness
POLISH_FILTER = ("highpass=f=80,equalizer=f=250:t=q:w=1:g=-1.5,equalizer=f=3200:t=q:w=1.2:g=2.5,"
                 # gentle compression: evens the voice without pulling up background noise between words
                 "acompressor=threshold=-16dB:ratio=1.8:attack=10:release=120:makeup=1,deesser=i=0.4,"
                 "loudnorm=I=-16:TP=-1.5:LRA=9")


def worker_python() -> Path:
    py = Path(os.getenv("DEVSHORTS_CLONE_PYTHON", ROOT / ".venv-voice" / "bin" / "python"))
    if not py.exists():
        raise RuntimeError("voice clone env missing - run: bash setup_voice_clone.sh")
    return py


def source_ref(name: str | None = None) -> Path:
    """The recording to clone: DEVSHORTS_VOICE_REF (a file name in assets/voice/) or voice_ref.*"""
    name = name or REF_NAME
    if name:
        src = VOICE_DIR / name
        if not src.exists():
            raise RuntimeError(f"{src} not found - check DEVSHORTS_VOICE_REF in .env")
        return src
    src = next((p for p in sorted(VOICE_DIR.glob("voice_ref.*")) if p.suffix != ".tmp"), None)
    if not src:
        raise RuntimeError(f"no voice_ref.wav/.m4a in {VOICE_DIR} - record ~30 s of yourself first")
    return src


def reference_wav(src: Path) -> Path:
    """Recording -> 24 kHz mono wav, leading silence cut, first 15 s (the model only listens to ~10 s)."""
    cached = VOICE_DIR / f".ref_{src.stem}.wav"
    if not cached.exists() or cached.stat().st_mtime < src.stat().st_mtime:
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", str(src),
                        "-af", "silenceremove=start_periods=1:start_threshold=-40dB",
                        "-t", "15", "-ac", "1", "-ar", "24000", str(cached)], check=True)
    return cached


def speech_segments(audio, sr: int, start: float, end: float) -> list[tuple[float, float]]:
    """Where speech actually is inside one chunk: frames within 30 dB of the chunk's loudest part,
    with pauses shorter than 0.12 s bridged. The model sometimes pauses mid-line; this finds those pauses."""
    import numpy as np
    a = audio[int(start * sr): int(end * sr)]
    win = int(0.02 * sr)
    if len(a) < win * 3:
        return [(start, end)]
    frames = a[: len(a) // win * win].reshape(-1, win)
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    loud = db > db.max() - 30
    segs, i = [], 0
    while i < len(loud):
        if loud[i]:
            j = i
            while j < len(loud) and loud[j]:
                j += 1
            segs.append([i, j])
            i = j
        else:
            i += 1
    merged = []
    for seg in segs:                                    # bridge tiny gaps (between words, not real pauses)
        if merged and (seg[0] - merged[-1][1]) * 0.02 < 0.12:
            merged[-1][1] = seg[1]
        else:
            merged.append(seg)
    return [(start + a0 * 0.02, start + b0 * 0.02) for a0, b0 in merged] or [(start, end)]


def word_timings(chunks_meta: list[dict], segments: list | None = None) -> list[dict]:
    """Word times inside each chunk. With `segments` (real speech parts per chunk, from speech_segments), words
    live on spoken time only, and sentence/comma ends snap to the real pauses - so mid-line pauses the model
    adds don't drift the captions. [chuckle] etc. take time but make no word."""
    words = []
    for ci, chunk in enumerate(chunks_meta):
        spoken = speech.PAUSE.sub(" ", chunk["text"])
        items, ends = [], []                         # (word or None, weight); ends[k]: punctuation after item k
        for raw in spoken.split():
            if speech.TAG.fullmatch(raw.strip(".,!?")):
                items.append((None, 8))
                ends.append(False)
                continue
            tok = re.sub(r"^[^\w']+|[^\w']+$", "", raw)
            if tok:
                items.append((tok, len(tok) + 2))    # +2 so short words still get time
                ends.append(raw.rstrip("\"')")[-1:] in ".!?,;:")
        if not any(tok for tok, _ in items):
            continue
        segs = segments[ci] if segments else [(chunk["start"], chunk["end"])]
        talk = sum(b - a for a, b in segs) or 1e-6
        weights = [w for _, w in items]
        total = sum(weights)

        # anchors: (item index, position on the speech-only clock). Punctuation snaps to the nearest real pause.
        gap_pos, acc = [], 0.0
        for a, b in segs[:-1]:
            acc += b - a
            gap_pos.append(acc)
        anchors, used, run = [(0, 0.0)], set(), 0.0
        for k, w in enumerate(weights[:-1]):
            run += w
            if not ends[k] or not gap_pos:
                continue
            guess = run / total * talk
            options = [(abs(g - guess), j) for j, g in enumerate(gap_pos) if j not in used and g > anchors[-1][1]]
            if options:
                dist, j = min(options)
                if dist < 0.35 * talk:
                    anchors.append((k + 1, gap_pos[j]))
                    used.add(j)
        anchors.append((len(items), talk))

        def real_time(x: float) -> float:            # speech-only clock -> real time
            for a, b in segs:
                if x <= b - a + 1e-9:
                    return a + x
                x -= b - a
            return segs[-1][1]

        for (k0, p0), (k1, p1) in zip(anchors, anchors[1:]):
            span_w = sum(weights[k0:k1]) or 1
            pos = p0
            for k in range(k0, k1):
                dur = (p1 - p0) * weights[k] / span_w
                tok = items[k][0]
                if tok:
                    s0, s1 = real_time(pos + 1e-6), real_time(pos + dur * 0.999)
                    words.append({"word": tok, "start": round(s0, 3), "end": round(max(s1, s0 + 0.05), 3)})
                pos += dur
    return words


def room_tone(seconds: float, sr: int, src: Path | None = None):
    """Your room's own background hiss, cut from the quiet moments of your recording, looped to `seconds`."""
    import numpy as np
    src = src or source_ref()
    raw = subprocess.run([FFMPEG, "-loglevel", "error", "-i", str(src), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
                         check=True, capture_output=True).stdout
    ref = np.frombuffer(raw, dtype=np.float32)
    win = int(0.05 * sr)
    frames = ref[: len(ref) // win * win].reshape(-1, win)
    rms = np.sqrt((frames ** 2).mean(axis=1))
    quiet = frames[(rms > 0) & (rms <= np.percentile(rms[rms > 0], 12))]   # the gaps between your words
    if len(quiet) < 6:
        return np.zeros(int(seconds * sr), dtype=np.float32)
    tone = quiet.reshape(-1)
    fade = np.linspace(0, 1, win)                    # soften the joins between the cut-out bits
    tone = np.concatenate([np.concatenate([f[:win] * fade, f[win:]]) if len(f) > win else f
                           for f in np.array_split(tone, max(len(tone) // (win * 4), 1))])
    reps = int(np.ceil(seconds * sr / len(tone)))
    return np.tile(tone, reps)[: int(seconds * sr)].astype(np.float32)


def add_room_tone(wav_path: Path, src: Path | None = None) -> None:
    """Fill the pauses with room tone so the voice never drops into dead digital silence."""
    import wave
    import numpy as np
    with wave.open(str(wav_path), "rb") as w:
        sr = w.getframerate()
        voice = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767
    tone = room_tone(len(voice) / sr + 0.1, sr, src)[: len(voice)]    # +0.1 s then cut: lengths always match
    tone = np.pad(tone, (0, len(voice) - len(tone)))
    mixed = np.clip(voice + tone * 0.9, -1, 1)
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((mixed * 32767).astype("<i2").tobytes())


def chunk_segments(wav: Path, meta: list[dict]) -> list:
    import wave
    import numpy as np
    with wave.open(str(wav), "rb") as w:
        sr = w.getframerate()
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767
    return [speech_segments(audio, sr, m["start"], m["end"]) for m in meta]


def change_speed(wav: Path, speed: float) -> None:
    """Tempo change without pitch change (ffmpeg atempo), in place."""
    tmp = wav.with_suffix(".speed.wav")
    subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", str(wav), "-af", f"atempo={speed}", str(tmp)], check=True)
    tmp.replace(wav)


def encode(wav: Path, mp3: Path, polish: bool) -> None:
    tmp = mp3.with_suffix(".mp3.part")
    cmd = [FFMPEG, "-loglevel", "error", "-y", "-i", str(wav)]
    if polish:
        cmd += ["-af", POLISH_FILTER, "-ar", "24000"]
    subprocess.run(cmd + ["-codec:a", "libmp3lame", "-b:a", "192k", "-f", "mp3", str(tmp)], check=True)
    tmp.replace(mp3)


def synthesize(chunks: list[dict], out_dir: Path, stem: str = "voice") -> list[dict]:
    """Planned chunks (speech.plan) -> out_dir/<stem>.mp3 in your voice. Returns word timings."""
    out_dir.mkdir(parents=True, exist_ok=True)
    src = source_ref()
    job = {
        "ref": str(reference_wav(src)),
        "chunks": [{"text": c["text"], "gap": round(c["gap"] * PACE, 3)} for c in chunks],
        "out_wav": str(out_dir / f"{stem}.clone.wav"),
        "out_json": str(out_dir / f"{stem}.chunks.json"),
        "model": MODEL,
        "exaggeration": EXAGGERATION,
        "cfg": CFG,
    }
    job_file = out_dir / f"{stem}.clone_job.json"
    job_file.write_text(json.dumps(job, indent=2), encoding="utf-8")
    subprocess.run([str(worker_python()), str(WORKER), str(job_file)], check=True, cwd=ROOT)

    meta = json.loads(Path(job["out_json"]).read_text(encoding="utf-8"))
    if abs(SPEED - 1.0) > 0.001:
        change_speed(Path(job["out_wav"]), SPEED)
        meta = [{**m, "start": round(m["start"] / SPEED, 3), "end": round(m["end"] / SPEED, 3)} for m in meta]
    segments = chunk_segments(Path(job["out_wav"]), meta)  # before room tone: pauses are still clean
    add_room_tone(Path(job["out_wav"]), src)
    encode(Path(job["out_wav"]), out_dir / f"{stem}.mp3", POLISH)
    for leftover in (job_file, Path(job["out_wav"]), Path(job["out_json"])):
        leftover.unlink(missing_ok=True)
    return word_timings(meta, segments)


COMPARE_TEXT = ("So here's the thing. This function looks perfectly fine, right? But run it twice... "
                "and the second call is broken. Let me show you why.")


def compare(text: str = COMPARE_TEXT) -> Path:
    """Same text, every recording in assets/voice x (turbo, standard lively) -> jobs/_voice_compare/*.mp3"""
    out = ROOT / "jobs" / "_voice_compare"
    out.mkdir(parents=True, exist_ok=True)
    refs = sorted(p for p in VOICE_DIR.glob("voice_ref*") if p.suffix.lower() in {".m4a", ".wav", ".mp3", ".ogg"}
                  and "backup" not in p.stem)
    chunks = [{"text": c["text"], "gap": round(c["gap"] * PACE, 3)} for c in speech.plan(text, keep_sound_tags=False)]
    variants = []
    for src in refs:
        take = src.stem.replace("voice_ref", "").strip("_") or "take1"
        for model, ex, label in (("turbo", 0.5, "turbo"), ("standard", 0.65, "standard_lively")):
            name = f"{take}_{label}"
            variants.append({"name": name, "ref": str(reference_wav(src)), "model": model, "exaggeration": ex,
                             "out_wav": str(out / f"{name}.wav"), "out_json": str(out / f"{name}.json"), "src": src})
    job_file = out / "compare_job.json"
    job_file.write_text(json.dumps({"chunks": chunks, "variants": [{k: v for k, v in x.items() if k != "src"}
                                                                   for x in variants]}, indent=2), encoding="utf-8")
    print(f"compare: {len(variants)} versions ({len(refs)} recording(s) x 2 models) - this takes a while on CPU")
    subprocess.run([str(worker_python()), str(WORKER), str(job_file)], check=True, cwd=ROOT)
    for v in variants:
        wav = Path(v["out_wav"])
        add_room_tone(wav, v["src"])
        encode(wav, out / f"{v['name']}.mp3", polish=True)
        if v is variants[0]:
            encode(wav, out / f"{v['name']}_no_polish.mp3", polish=False)   # hear what the polish does
        wav.unlink(missing_ok=True)
        Path(v["out_json"]).unlink(missing_ok=True)
    job_file.unlink(missing_ok=True)
    return out


def run(script_id: str) -> None:
    script = get_script(script_id)
    out = job_dir(script_id)
    from src.settings import is_long
    scenes = get_scenes(script)
    profile = "long" if is_long(script) else "short"
    chunks = speech.plan_script(script["hook"], [scene["say"] for scene in scenes], keep_sound_tags=MODEL == "turbo",
                                profile=profile, leads=speech.scene_leads(scenes, profile))
    words = synthesize(chunks, out)
    if not words:
        raise RuntimeError("voice clone produced no words - check the script text")
    (out / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")

    duration = words[-1]["end"]
    print(f"voice [clone / {MODEL}]: {len(words)} words, ~{duration:.1f}s -> {out / 'voice.mp3'}")
    if duration > 58:
        print("warning: over 58s - Shorts must stay under 60s, trim the narration")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--sample":
        test_dir = ROOT / "jobs" / "_voice_test"
        synthesize(speech.plan(sys.argv[2], keep_sound_tags=MODEL == "turbo"), test_dir, stem="clone_sample")
        print(f"listen: {test_dir / 'clone_sample.mp3'}")
    elif len(sys.argv) >= 2 and sys.argv[1] == "--compare":
        folder = compare(sys.argv[2]) if len(sys.argv) == 3 else compare()
        print(f"listen and pick: {folder}")
        for f in sorted(folder.glob("*.mp3")):
            print("  ", f.name)
    elif len(sys.argv) == 2:
        run(sys.argv[1])
    else:
        sys.exit('usage: python -m src.voice_clone <script_id> | --sample "text" | --compare ["text"]')
