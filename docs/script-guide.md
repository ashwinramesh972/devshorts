# Writing scripts for DevShorts

The full reference for the script JSON: scenes, speech markup, the animated scene types, the special formats and long videos.
For an overview of the project, see the [README](../README.md).

## Script format
Old style (one code card): `"narration"` + `"code"`.
New style (multiple cards) - use `"scenes"`; each scene's card appears when its first word is spoken:
```json
"scenes": [
  {"say": "Defaults are created once...", "visual": {"type": "code", "code": "...", "highlight": [1]}},
  {"say": "The fix: default to None.",    "visual": {"type": "compare", "before": "...", "after": "..."}},
  {"say": "Same for dicts and sets.",     "visual": {"type": "text", "text": "Never use a mutable default", "sub": "optional"}}
]
```
Rules: no emojis in "say"; keep each snippet under ~10 lines; whole video under 58s.

## Writing hooks (the first 2 seconds decide everything)
- One punchy full sentence, not a fragment: "It's 1 AM, and checkout is timing out." beats "1 AM."
  (very short pieces also make the voice drag).
- Say the problem or the surprise, not the topic: "This function remembers things it shouldn't."
- Optional second beat after a `[pause 0.4]`: "Nobody changed the code."
- The hook text appears big over the first scene's opening frame, so make scene 1 visual (alert, code, graph).
- `"hook_text"` (optional, 1-6 words): the on-screen headline, in DIFFERENT words from the spoken hook, e.g.
  spoken "It's 1 AM, and checkout is timing out." + headline "PROD DOWN. NO DEPLOY." The last word is in the
  series colour; the spoken hook shows in the captions underneath.
- Loop: Shorts replay automatically and the video fades back to its first frame at the end, so write a last line
  that leads into the hook ("...or the next time it's 1 AM, this could be you." -> "It's 1 AM, and checkout...").

## Speech markup (pauses + human sounds)
Write these inside "hook" / "say" / "narration" so it sounds like explaining, not reading:
- `[pause]` 0.7 s, `[pause 1.2]` your own length, `...` a 0.5 s "let it sink in" beat
- `[chuckle]` `[laugh]` `[sigh]` `[cough]` - cloned voice (turbo) only; stripped for edge-tts and captions
Without markup you still get rhythm: longer pauses after questions, a breath after the hook.
Very short lines are voiced together with the next sentence (alone, the model drags them out). After an
explicit `[pause]`, keep the next line at least ~6 words for the same reason.
Tune in `.env`: `DEVSHORTS_CLONE_PACE=1.2` (more relaxed) or `0.85` (snappier).
Sound effects: `DEVSHORTS_SFX=subtle` (default), `full` or `off`.

Pick your best voice by ear: `python -m src.voice_clone --compare` renders one test line with every
`assets/voice/voice_ref*` recording x (turbo, standard) into `jobs/_voice_compare/`. Then set in `.env`:
`DEVSHORTS_VOICE_REF=voice_ref_take2.m4a`, `DEVSHORTS_CLONE_MODEL=standard`, `DEVSHORTS_CLONE_EXAGGERATION=0.65`.
Voice polish (EQ, compression, YouTube loudness) is on by default; `DEVSHORTS_VOICE_POLISH=off` to skip.

Example: `"say": "So what does this print? [pause] Not what you think... [chuckle] Here's why."`

## Animated renderer (Remotion)
`renderer/` draws the video in React: kinetic hook, code that types itself (with the odd typo + backspace),
camera push on the highlighted line, before/after swap, word-highlight captions, branded frame with a live 1AM clock.
Key clicks in the sound stage line up with the typing (both read `src/timeline.py`).

This is the default renderer. `DEVSHORTS_RENDERER=classic` in `.env` switches back to the old still cards.
First render runs `npm install` in `renderer/` and Remotion downloads its own headless Chrome (one time).
Optional: `DEVSHORTS_HANDLE=@yourhandle`, `DEVSHORTS_RENDER_CONCURRENCY=2` (faster, more RAM).
Preview/tweak the design live: `cd renderer && npm run studio` (uses `src/sample-props.json`).

### Animated scene types and extras (Remotion renderer)
- code scene extras: `"run": "output text"` (cursor clicks Run, output streams; error lines go red + shake),
  `"mark": {"line": 2, "note": "shared!"}` (hand-drawn circle + arrow + note)
- `compare` animates as a diff: changed lines struck out red, fix slides in green
- `{"type": "alert", "alerts": [{"app": "prod-monitor", "text": "p95 latency above 4s"}]}` - 1AM lock screen, phone buzzes
- `{"type": "graph", "label": "p95 latency", "unit": "ms", "points": [110, 130, 4200], "threshold": 1000}`
- `{"type": "logs", "title": "api.log", "lines": ["INFO ...", "ERROR ..."]}` - tail -f, errors flash red
- `{"type": "terminal", "command": "EXPLAIN ...", "output": "Seq Scan on orders"}`
See `inc-missing-index-007` in the queue for an example that uses all of them.

### Formats: spot the bug, quiz, race
- Spot the bug: add `"countdown": 3` to a code scene (optional `"prompt": "SPOT THE BUG"`), and put a
  `[pause 3]` in that scene's narration where viewers should think. The code finishes typing before the pause,
  the countdown fills it, then the camera + `mark` reveal the bug.
- `{"type": "quiz", "question": "What does this print?", "code": "...", "options": ["A", "B", "C"], "answer": 1}`
  (answer = index, 0 = first; 2-4 options; code optional). Also put `[pause 3]` in its narration.
- `{"type": "race", "left": {"label": "list", "code": "...", "ms": 12400}, "right": {"label": "set", "code": "...", "ms": 2}}`
  - timers race; the faster side finishes with a check, the slower lands red.
See `py-list-vs-set-008` in the queue for all three.

## Long videos (16:9 lessons)
Add `"format": "long"` to a script and it renders 1920x1080 with the same scene types as the Shorts, plus:
- `chapter` - a chapter card: `{"type": "chapter", "title": "Names, not boxes", "sub": "optional line"}`.
  The card shows the full chapter list, and every scene after it shows the chapter name as its title.
  The YouTube description gets chapter timestamps automatically (YouTube needs 3+ chapters).
- `assignment` - the end-of-lesson questions, no answers on screen:
  `{"type": "assignment", "questions": ["...", "...", "..."], "footer": "optional"}`
- `[line 2]` / `[lines 2-3]` inside a code scene's `say`: that line lights up as the next word is spoken,
  the rest dim (`[line 0]` clears it). Silent - never read out. Lines never light up before they're typed.
- Checkpoints mid-lesson are ordinary `quiz` scenes - use `"countdown": 5` and `[pause 5]` for a longer think.

Lessons are paced like a teacher (src/speech.py PROFILES["long"]): a calmer voice (-6%), a beat after
every sentence, a breath between scenes, and new code appears in silence first so it can be read before
it's explained. The cold open keeps the Short pace. Shorts are unchanged.

Extra fields for the dashboard's Long tab: `"week": 1, "day": "mon", "track": "Python", "topic": "1.1"`
(the header pill shows "PYTHON · 1.1"). Long scripts can have up to 4000 spoken words (~25 minutes).
`lv-test-30s` in the queue is a 30-second test of the whole format.
