"""Stage: captions. words.json -> captions.json + one transparent PNG per caption chunk (jobs/<id>/captions/).

Chunks are short (max 3 words) and break on pauses, which is the punchy style Shorts use.
Run on its own:  python -m src.captions py-decorators-001
"""
import json
import sys

from PIL import Image, ImageDraw

from src.job_queue import get_script, job_dir
from src.visuals import SERIES_ACCENT, W, font

MAX_WORDS = 3
PAUSE_BREAK = 0.25      # seconds of silence that forces a new chunk
CAPTION_H = 260
FONT_SIZE = 84


def build_chunks(words: list[dict]) -> list[dict]:
    chunks, current = [], []
    for i, w in enumerate(words):
        current.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        pause = nxt is not None and nxt["start"] - w["end"] > PAUSE_BREAK
        if len(current) == MAX_WORDS or pause or nxt is None:
            chunks.append({
                "text": " ".join(x["word"] for x in current),
                "start": current[0]["start"],
                # hold each chunk until the next one starts, so captions never flicker off mid-sentence
                "end": nxt["start"] if nxt and not pause else current[-1]["end"] + 0.15,
            })
            current = []
    return chunks


def render_chunk(text: str, accent: str, path) -> None:
    img = Image.new("RGBA", (W, CAPTION_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    size = FONT_SIZE
    fnt = font("bold", size)
    while draw.textlength(text.upper(), font=fnt) > W - 120 and size > 48:
        size -= 4
        fnt = font("bold", size)
    words = text.upper().split()
    # last word in the chunk gets the series accent colour - gives the eye an anchor
    total = draw.textlength(" ".join(words), font=fnt)
    x = (W - total) / 2
    for i, word in enumerate(words):
        colour = accent if i == len(words) - 1 and len(words) > 1 else "white"
        draw.text((x, CAPTION_H / 2), word, font=fnt, fill=colour, anchor="lm", stroke_width=8, stroke_fill="black")
        x += draw.textlength(word + " ", font=fnt)
    img.save(path)


def run(script_id: str) -> None:
    script = get_script(script_id)
    out = job_dir(script_id)
    words = json.loads((out / "words.json").read_text(encoding="utf-8"))
    accent = SERIES_ACCENT.get(script.get("series", "concept"), "white")

    from src.settings import is_long, renderer
    chunks = build_chunks(words)
    if is_long(script) or renderer() == "remotion":      # the animated renderer draws captions itself
        (out / "captions.json").write_text(json.dumps(chunks, indent=2), encoding="utf-8")
        print(f"captions: {len(chunks)} chunks -> {out / 'captions.json'}")
        return
    cap_dir = out / "captions"
    cap_dir.mkdir(exist_ok=True)
    for i, chunk in enumerate(chunks):
        chunk["image"] = f"captions/{i:03d}.png"
        render_chunk(chunk["text"], accent, out / chunk["image"])

    (out / "captions.json").write_text(json.dumps(chunks, indent=2), encoding="utf-8")
    print(f"captions: {len(chunks)} chunks -> {cap_dir}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.captions <script_id>")
    run(sys.argv[1])
