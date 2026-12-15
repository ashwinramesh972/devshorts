"""Stage: voice. hook + narration -> jobs/<id>/voice.mp3 and words.json (word timings for captions).

Default engine: Microsoft edge-tts (free, online). Voiced chunk by chunk with the same pause planner as the
cloned voice (src/speech.py: [pause], "...", natural beats), then polished. DEVSHORTS_VOICE=clone uses your voice.

Run on its own:  python -m src.voice py-decorators-001
"""
import asyncio
import json
import os
import subprocess
import sys

import edge_tts
from dotenv import load_dotenv

from src import speech
from src.job_queue import get_script, job_dir
from src.visuals import get_scenes

# One voice per series, so each content type has its own identity.
SERIES_VOICES = {
    "concept": "en-US-AvaNeural",      # warm, calm - suits explainers ("What is a decorator?")
    "incident": "en-US-AndrewNeural",  # more urgent - suits war stories ("Prod broke at 1am")
}
DEFAULT_SERIES = "concept"
load_dotenv()  # DEVSHORTS_VOICE=clone in .env switches to your cloned voice (src/voice_clone.py)
RATE = "+5%"                  # a touch faster suits Shorts
RATES = {"short": RATE, "long": "-6%"}   # lessons: a calm teaching pace, ~140 words a minute
TICKS_PER_SECOND = 10_000_000  # edge-tts reports offsets in 100-nanosecond units
SR = 24000


def _decode(mp3: bytes):
    """mp3 bytes -> mono float32 at SR (numpy)."""
    import numpy as np
    from src.voice_clone import FFMPEG
    raw = subprocess.run([FFMPEG, "-loglevel", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         input=mp3, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


async def _chunk(text: str, voice: str, rate: str = RATE) -> tuple[bytes, list[dict]]:
    """One chunk from edge-tts, with retries (it's an online service)."""
    for attempt in range(3):
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            audio, words = bytearray(), []
            async for part in communicate.stream():
                if part["type"] == "audio":
                    audio.extend(part["data"])
                elif part["type"] == "WordBoundary":
                    start = part["offset"] / TICKS_PER_SECOND
                    words.append({"word": part["text"], "start": start,
                                  "end": start + part["duration"] / TICKS_PER_SECOND})
            if audio:
                return bytes(audio), words
        except Exception as exc:                      # network hiccup: wait and retry
            if attempt == 2:
                raise RuntimeError(f"edge-tts failed (check internet): {exc}") from exc
        await asyncio.sleep(2 * (attempt + 1))
    raise RuntimeError("edge-tts returned no audio - check the voice name and your internet")


async def _synthesize_planned(chunks: list[dict], voice: str, rate: str = RATE):
    """Each planned chunk separately, joined with the planner's pauses. Word times stay exact (edge-tts
    reports them), shifted by where each chunk lands."""
    import numpy as np
    pieces, words, cursor = [], [], 0.0
    for i, chunk in enumerate(chunks):
        mp3, chunk_words = await _chunk(speech.clean(chunk["text"]), voice, rate)
        audio = _decode(mp3)
        loud = np.where(np.abs(audio) > max(float(np.abs(audio).max()), 1e-6) * 0.01)[0]
        lead = max(int(loud[0]) - int(0.03 * SR), 0) if len(loud) else 0          # trim edge-tts padding,
        tail = min(int(loud[-1]) + int(0.06 * SR), len(audio)) if len(loud) else len(audio)  # keep a breath
        audio = audio[lead:tail]
        shift = cursor - lead / SR
        words += [{"word": w["word"], "start": round(max(w["start"] + shift, 0.0), 3),
                   "end": round(max(w["end"] + shift, 0.05), 3)} for w in chunk_words]
        pieces.append(audio)
        cursor += len(audio) / SR
        if i < len(chunks) - 1:
            gap = int(chunk["gap"] * SR)
            pieces.append(np.zeros(gap, dtype=np.float32))
            cursor += gap / SR
        print(f"voice: {i + 1}/{len(chunks)} - {chunk['text'][:50]}", flush=True)
    return np.concatenate(pieces), words


def run(script_id: str) -> None:
    if os.getenv("DEVSHORTS_VOICE", "edge").lower() == "clone":
        from src import voice_clone
        return voice_clone.run(script_id)
    import wave
    import numpy as np
    from src.voice_clone import POLISH, encode
    from src.settings import is_long

    script = get_script(script_id)
    out = job_dir(script_id)
    series = script.get("series", DEFAULT_SERIES)
    voice = os.getenv("DEVSHORTS_EDGE_VOICE") or SERIES_VOICES[series]   # try others: DEVSHORTS_EDGE_VOICE=en-US-BrianNeural
    pace = float(os.getenv("DEVSHORTS_CLONE_PACE", "1.0"))
    # same pause planner as the cloned voice: [pause], "...", natural beats between sentences and scenes
    profile = "long" if is_long(script) else "short"          # lessons get a teacher's pace (speech.PROFILES)
    scenes = get_scenes(script)
    chunks = speech.plan_script(script["hook"], [scene["say"] for scene in scenes], keep_sound_tags=False,
                                profile=profile, leads=speech.scene_leads(scenes, profile))
    chunks = [{**c, "gap": c["gap"] * pace} for c in chunks]

    audio, words = asyncio.run(_synthesize_planned(chunks, voice, RATES[profile]))
    if not words:
        raise RuntimeError("edge-tts returned no word timings - check the voice name and your internet")
    wav = out / "voice.edge.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    encode(wav, out / "voice.mp3", POLISH)        # temp file + rename inside: never a broken voice.mp3
    wav.unlink(missing_ok=True)
    (out / "words.json").write_text(json.dumps(words, indent=2), encoding="utf-8")

    duration = words[-1]["end"]
    print(f"voice [{series} / {voice}]: {len(words)} words, {len(chunks)} chunks, ~{duration:.1f}s -> {out / 'voice.mp3'}")
    if profile == "short" and duration > 58:
        print("warning: over 58s - Shorts must stay under 60s, trim the narration")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.voice <script_id>")
    run(sys.argv[1])
