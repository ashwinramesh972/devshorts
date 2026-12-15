"""Voice-clone worker. Runs inside .venv-voice (its own env: Chatterbox needs numpy<2 / torch 2.6,
which would clash with the main pipeline). Called by src/voice_clone.py - you don't run this directly.

  .venv-voice/bin/python src/clone_worker.py job.json

job.json: {"ref": "ref.wav", "chunks": [{"text": "sentence", "gap": 0.3}, ...], "out_wav": "voice.wav",
           "out_json": "chunks.json", "model": "turbo"|"standard", "exaggeration": 0.5}
   or, to compare voices:  {"chunks": [...], "variants": [{"ref", "model", "exaggeration", "out_wav", "out_json"}, ...]}
Writes one 16-bit mono wav per voice (every chunk followed by its pause) plus chunks.json:
[{"text": ..., "start": s, "end": s}, ...] so the caller can time each word.
"""
import gc
import json
import sys
import time
import wave

import numpy as np
import torch

EDGE_PAD = 0.05     # seconds of breath kept either side of a trimmed chunk
SILENCE = 0.012     # amplitude (relative to the chunk's peak) below which we call it silence


def load_model(kind: str, device: str):
    if kind == "standard":
        from chatterbox.tts import ChatterboxTTS
        model = ChatterboxTTS.from_pretrained(device=device)
    else:
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        model = ChatterboxTurboTTS.from_pretrained(device=device)
    if hasattr(model, "norm_loudness"):
        # Turbo's loudness step multiplies by a numpy float64; under NumPy 2 that turns the whole clip
        # into float64 and the tokenizer crashes ("expected scalar type Double but found Float").
        orig = model.norm_loudness
        model.norm_loudness = lambda wav, sr, **kw: np.asarray(orig(wav, sr, **kw), dtype=np.float32)
    return model


def trim(audio: np.ndarray, sr: int) -> np.ndarray:
    """Cut leading/trailing silence so chunk times line up with real speech, with short fades (no clicks)."""
    peak = float(np.abs(audio).max()) if audio.size else 0.0
    if peak == 0:
        return audio
    loud = np.where(np.abs(audio) > peak * SILENCE)[0]
    pad = int(EDGE_PAD * sr)
    out = audio[max(loud[0] - pad, 0): min(loud[-1] + pad, len(audio))].copy()
    f = min(int(0.02 * sr), len(out) // 4)
    if f > 0:
        out[:f] *= np.linspace(0, 1, f)
        out[-f:] *= np.linspace(1, 0, f)
    return out


def speak(model, kind: str, chunks: list[dict], exaggeration: float, label: str = "", cfg: float = 0.5):
    sr = model.sr
    pieces, meta, cursor = [], [], 0.0
    for i, chunk in enumerate(chunks, 1):
        t = time.time()
        with torch.inference_mode():
            if kind == "standard":
                # cfg_weight: lower = slower, more deliberate delivery. 0.5 keeps a natural pace.
                wav = model.generate(chunk["text"], exaggeration=exaggeration, cfg_weight=cfg)
            else:
                wav = model.generate(chunk["text"])
        audio = trim(wav.squeeze(0).cpu().numpy().astype(np.float32), sr)
        start = cursor
        pieces.append(audio)
        cursor += len(audio) / sr
        meta.append({"text": chunk["text"], "start": round(start, 3), "end": round(cursor, 3)})
        if i < len(chunks):
            gap = int(chunk["gap"] * sr)
            pieces.append(np.zeros(gap, dtype=np.float32))
            cursor += gap / sr
        print(f"clone{label}: {i}/{len(chunks)} done ({time.time() - t:.0f}s) - {chunk['text'][:50]}", flush=True)
    full = np.concatenate(pieces) if pieces else np.zeros(1, dtype=np.float32)
    full = full / max(float(np.abs(full).max()), 1e-6) * 0.89   # normalise to about -1 dBFS
    return full, meta, cursor, sr


def write(path: str, audio: np.ndarray, sr: int) -> None:
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sr)
        out.writeframes((audio * 32767).astype("<i2").tobytes())


def main(job_path: str) -> None:
    job = json.load(open(job_path, encoding="utf-8"))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    chunks = [c if isinstance(c, dict) else {"text": c, "gap": job.get("gap", 0.28)} for c in job["chunks"]]
    variants = job.get("variants") or [{k: job.get(k) for k in ("ref", "model", "exaggeration", "cfg", "out_wav", "out_json")}]
    t0 = time.time()
    for kind in dict.fromkeys(v.get("model") or "turbo" for v in variants):   # load each model once
        print(f"clone: loading {kind} model on {device} (first run downloads it)...", flush=True)
        model = load_model(kind, device)
        for v in [v for v in variants if (v.get("model") or "turbo") == kind]:
            model.prepare_conditionals(v["ref"])
            label = f" [{v.get('name')}]" if v.get("name") else ""
            full, meta, total, sr = speak(model, kind, chunks, v.get("exaggeration") or 0.5, label,
                                          v.get("cfg") if v.get("cfg") is not None else 0.5)
            write(v["out_wav"], full, sr)
            json.dump(meta, open(v["out_json"], "w", encoding="utf-8"), indent=2)
            print(f"clone{label}: {total:.1f}s of audio", flush=True)
        del model
        gc.collect()                                   # free RAM before the next model loads
    print(f"clone: finished in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
