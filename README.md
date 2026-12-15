# DevShorts

A local pipeline that turns a JSON script into a finished, narrated, animated coding video: vertical YouTube Shorts, and 16:9 long-form lessons. You write what to say and what to show; the pipeline handles the voice, animation, captions, sound and final encode.

I built it to run my faceless coding channel, The 1AM Dev, without screen-recording or editing anything by hand.

**Stack:** Python · Remotion (React) · FFmpeg · edge-tts / local voice clone (Chatterbox) · NumPy · Flask · React + MUI

![Three frames from a Short: the hook headline, code with the highlighted line, and the fix](docs/images/shorts.jpg)

![Four frames from a 16:9 lesson: chapter card, line-by-line code highlight, quiz checkpoint with countdown, and the assignment](docs/images/lessons.jpg)

## How it works

```
queue/scripts.json
      │
      ▼
 voice ──▶ visuals ──▶ captions ──▶ sound ──▶ assemble ──▶ metadata
 (TTS +     (scene      (word-       (generated  (Remotion     (title,
  pause      timeline)   timed)       SFX +       render →      description,
  planner)                            music bed)  final.mp4)    tags, chapters)
```

`run.py` chains the stages. A stage that fails stops the run and leaves the script's status unchanged, so a fix and a re-run pick up cleanly (`pending → ready → published`). The dashboard calls the same `run_pipeline()` as the CLI.

### Design decisions

- **One shared timeline.** `src/timeline.py` decides every timing once: scene cuts, when typing starts and ends, characters per second, an occasional typo and backspace, the camera push onto the highlighted line, countdowns placed inside the narration's longest pause. The Remotion renderer and the sound stage both read it, so every key click lands on a typed character and every whoosh on a cut.
- **Speech that sounds explained, not read.** A pause planner (`src/speech.py`) turns markup like `[pause]`, `...` and `[chuckle]` into rhythm, voices the script in chunks, and polishes the audio (EQ, compression, loudness for YouTube). Word timings come from the TTS engine, and scene boundaries are matched by letters rather than word counts, so they survive the engine splitting words differently.
- **Two formats, one set of components.** Shorts and lessons share every scene component. Layout values live in `renderer/src/theme.js` as live bindings that each composition switches (`Short` 1080×1920, `Long` 1920×1080), instead of keeping two copies of each scene.
- **Pacing per format.** Shorts are tight. Lessons use a teacher's pace: a calmer voice, a beat after every sentence, new code typed in silence before it's explained, and `[line 2]` markers in the narration that light up a code line as the voice reaches it. Pacing is a profile of numbers, so changing lessons can't change Shorts; I checked the Shorts output stayed identical after adding it.
- **Sound effects generated in code.** Thumps, whooshes, key clicks, buzzes and error beeps are synthesised with NumPy, so there are no licensed samples. An optional music bed ducks under the voice.
- **A render queue that runs unattended.** The dashboard's **Render all** renders a batch one video after another in a server-side thread, so you can close the browser. A failed video is logged with its error and the next one starts; the batch state is saved to disk, so after a restart it shows as interrupted and can be retried.

![Dashboard: Shorts and Long videos tabs, Render all, and the review panel with copy-ready metadata](docs/images/dashboard.jpg)

## Project layout

```
run.py                 CLI: render next / a specific script, list the queue, mark published
src/                   pipeline stages (voice, visuals, captions, sound, assemble, metadata),
                       timeline, speech planner, voice clone, settings, job queue, script validation
renderer/              Remotion (React) renderer: Short and Long compositions, scene components
dashboard/             Flask API + React/MUI web app (queue, batch rendering, review)
queue/scripts.json     the script queue (two demo scripts)
docs/script-guide.md   full script format reference
```

## Run it

Needs Python 3.10+, Node.js and FFmpeg. edge-tts needs an internet connection.

```bash
python -m venv .venv && source .venv/bin/activate     # .venv\Scripts\activate on Windows
pip install -r requirements.txt

python run.py list                    # show the queue
python run.py demo-dict-get           # render the demo Short → jobs/demo-dict-get/final.mp4
python run.py demo-lesson-names       # render the demo 16:9 lesson
```

The first render runs `npm install` in `renderer/`, and Remotion downloads its own headless Chrome. On Linux, `bash setup_linux.sh` does the one-time setup.

**Dashboard:**

```bash
cd dashboard/web && npm install && npm run build && cd ../..
python -m dashboard.api               # http://localhost:5000
```

**Preview the animation design live:** `cd renderer && npm run studio`

Settings (voice engine, pace, sound-effect level, renderer, concurrency) come from a `.env` file; each stage documents its options at the top of its module. The optional voice clone runs in its own environment (`bash setup_voice_clone.sh`).

**Tests:** there's no automated test suite yet. Scripts are validated before rendering (`src/schema.py`, used by the dashboard when you add scripts), and I've checked changes by rendering frames and comparing output.

## Writing scripts

A script is a hook plus a list of scenes, each with narration and a visual:

```json
"scenes": [
  {"say": "Reading a key that isn't there raises a KeyError.", "visual": {"type": "code", "code": "...", "highlight": [2]}},
  {"say": "Use get, with a default.", "visual": {"type": "compare", "before": "...", "after": "..."}}
]
```

Add `"format": "long"` for a 16:9 lesson with chapter cards, line-by-line highlights and an end-of-lesson assignment. All scene types, speech markup and formats are in **[docs/script-guide.md](docs/script-guide.md)**.

## Status

Working and in regular use for Shorts. The long-form lesson format is new and still being tuned. Uploading is manual for now: each render writes copy-ready metadata, and the dashboard has a publish checklist.

---

Built by [Ashwin P](https://ashwin-p.vercel.app/). All rights reserved.
