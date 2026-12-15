"""Stage: assemble. title.png + scene cards + captions + mix.wav (or voice.mp3) -> jobs/<id>/final.mp4 (1080x1920, 30fps).

Timeline: hook card while the hook is spoken, then each scene card from the moment its first word is spoken.
Captions run only after the hook (the hook card already shows those words).
Run on its own:  python -m src.assemble py-decorators-001
"""
import json
import os
import sys
import time
from typing import Callable

import numpy as np
import proglog
from dotenv import load_dotenv
from moviepy import AudioFileClip, CompositeVideoClip, ImageClip, VideoClip
from PIL import Image

from src.job_queue import get_script, job_dir
from src.speech import clean
from src.visuals import CAPTION_ZONE_TOP, H, W, get_scenes

load_dotenv()
FPS = 30
TAIL = 0.6          # seconds of silence at the end so the last word isn't cut off
CAPTION_Y = CAPTION_ZONE_TOP
ZOOM = 0.04         # cards slowly zoom in by 4% - subtle motion keeps the eye busy


def slow_zoom(path, start: float, duration: float) -> VideoClip:
    """Card that zooms smoothly from 100% to 100+ZOOM% around its centre (sub-pixel, no jitter)."""
    base = Image.open(path).convert("RGB")

    def frame(t):
        inv = 1 / (1 + ZOOM * min(t / duration, 1))
        # affine maps each output pixel back to the source image, scaled about the centre
        coeffs = (inv, 0, W / 2 * (1 - inv), 0, inv, H / 2 * (1 - inv))
        return np.asarray(base.transform((W, H), Image.AFFINE, coeffs, resample=Image.BILINEAR))

    return VideoClip(frame, duration=duration).with_start(start)


def hook_end(script: dict, words: list[dict]) -> float:
    """Time when the last word of the hook finishes."""
    n = len(clean(script["hook"]).split())
    if not words:
        return 2.0
    return words[min(n, len(words)) - 1]["end"] + 0.2


class _FrameProgress(proglog.ProgressBarLogger):
    """Hooks MoviePy's frame counter and reports (fraction_done, seconds_left)."""

    def __init__(self, callback: Callable[[float, float | None], None]):
        super().__init__()
        self._report = callback  # not "callback": proglog loggers already use that name
        self.started = None
        self.last_sent = 0.0

    def bars_callback(self, bar, attr, value, old_value=None):
        if bar != "frame_index" or attr != "index":
            return  # ignore the (fast) audio pass
        total = self.bars[bar]["total"] or 1
        done = min((value + 1) / total, 1.0)
        now = time.time()
        if self.started is None:
            self.started = now
        if now - self.last_sent < 0.5 and done < 1.0:  # don't flood the caller
            return
        self.last_sent = now
        elapsed = now - self.started
        # steady encoding speed -> remaining = elapsed * (undone / done); skip the first noisy 2%
        left = elapsed * (1 - done) / done if done > 0.02 else None
        self._report(done, left)


def _norm(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def scene_starts(script: dict, words: list[dict], t_hook: float) -> list[float]:
    """When each scene's first word is spoken.

    Matches by letters, not word counts, so it survives TTS splitting words differently
    ("copy-pasting", "1am"). Small mismatches (numbers read out, symbols) are absorbed by scaling.
    """
    scenes = get_scenes(script)
    offsets, pos = [], len(_norm(clean(script["hook"])))
    for scene in scenes:
        offsets.append(pos)
        pos += len(_norm(clean(scene["say"])))

    word_offsets, cum = [], 0
    for w in words:
        word_offsets.append(cum)
        cum += len(_norm(w["word"]))
    scale = cum / pos if pos else 1

    times, first = [], []
    for off in offsets:
        target = off * scale
        idx = next((i for i, o in enumerate(word_offsets) if o >= target - 0.5), len(words) - 1)
        times.append(words[idx]["start"] if words else t_hook)
        first.append(idx)
    times[0] = t_hook
    from src.settings import is_long
    if is_long(script) and words:
        # lessons: cut to the new scene as soon as the previous one finishes speaking, so the silence before
        # the next line (reading time for new code - speech.scene_leads) happens ON the new scene
        for i in range(1, len(times)):
            if first[i] > 0:
                prev_end = words[first[i] - 1]["end"]
                times[i] = min(times[i], max(prev_end + 0.35, times[i] - 3.0))
    for i in range(1, len(times)):  # never go backwards
        times[i] = max(times[i], times[i - 1] + 0.3)
    return times


def run(script_id: str, on_progress: Callable[[float, float | None], None] | None = None) -> None:
    """on_progress(fraction_done, seconds_left) is called while encoding - used for ETA in CLI and dashboard."""
    from src.settings import is_long, renderer
    if renderer() == "remotion" or is_long(get_script(script_id)):   # long videos only exist in the animated renderer
        from src import render_remotion          # animated renderer (renderer/, React)
        return render_remotion.run(script_id, on_progress=on_progress)
    script = get_script(script_id)
    out = job_dir(script_id)
    words = json.loads((out / "words.json").read_text(encoding="utf-8"))
    chunks = json.loads((out / "captions.json").read_text(encoding="utf-8"))

    voice = AudioFileClip(str(out / "voice.mp3"))
    total = voice.duration + TAIL
    voice.close()
    # mix.wav (voice + sound effects + music, from the sound stage) already includes the tail
    mix = out / "mix.wav"
    audio = AudioFileClip(str(mix if mix.exists() else out / "voice.mp3"))
    t_hook = hook_end(script, words)

    starts = scene_starts(script, words, t_hook)
    ends = starts[1:] + [total]
    layers = [slow_zoom(out / "title.png", 0, t_hook)]
    for i, (start, end) in enumerate(zip(starts, ends)):
        layers.append(slow_zoom(out / f"scene_{i:02d}.png", start, end - start))
    print("assemble: scene cuts at " + ", ".join(f"{t:.1f}s" for t in starts))
    for c in chunks:
        if c["start"] < t_hook - 0.05:
            continue
        layers.append(
            ImageClip(str(out / c["image"]))
            .with_start(c["start"])
            .with_duration(max(c["end"] - c["start"], 0.1))
            .with_position(("center", CAPTION_Y))
        )

    video = CompositeVideoClip(layers, size=(W, H)).with_duration(total).with_audio(audio)
    final = out / "final.mp4"
    video.write_videofile(
        str(final), fps=FPS, codec="libx264", audio_codec="aac",
        preset="veryfast", threads=4,
        logger=_FrameProgress(on_progress) if on_progress else None,
    )
    audio.close()
    video.close()
    print(f"assemble: {total:.1f}s video -> {final}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.assemble <script_id>")
    run(sys.argv[1])
