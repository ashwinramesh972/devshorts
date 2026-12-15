"""The video's timeline, decided once in Python and shared by the animated renderer (Remotion) and the
sound stage - so every key click lands on a typed character and every whoosh on a cut.

  hook end, scene start/end, and for code scenes: when typing starts/ends, chars per second,
  an occasional typo (+ backspace), and when the camera pushes in on the highlighted line.
"""
import json
import random

from src.assemble import _norm, hook_end, scene_starts, TAIL
from src.settings import is_long
from src.speech import clean, line_tags
from src.job_queue import get_script, job_dir
from src.visuals import _code_lines, get_scenes

TYPE_DELAY = 0.35        # scene appears, then typing starts
MAX_TYPE_SHARE = 0.45    # typing never takes more than 45% of the scene...
CPS_MIN, CPS_MAX = 28, 90  # ...or goes slower/faster than this (chars per second)
TYPO_CHANCE = 0.5        # roughly every other code scene gets one human typo
TYPO_HOLD = 0.22         # how long the wrong letter stays before backspace
KEYS_NEARBY = {c: n for row in ("qwertyuiop", "asdfghjkl", "zxcvbnm") for i, c in enumerate(row)
               for n in [row[max(i - 1, 0)] if i else row[i + 1]]}


LONG_CPS = (22, 45)      # lessons: calmer typing you can follow


def _typing(code: str, start: float, end: float, rng: random.Random, allow_typo: bool = True,
            share: float = MAX_TYPE_SHARE, cps_range: tuple = (CPS_MIN, CPS_MAX)) -> dict:
    n = len(code)
    budget = max((end - start - TYPE_DELAY) * share, 0.6)
    cps = min(max(n / budget, cps_range[0]), cps_range[1])
    t0 = start + TYPE_DELAY
    typo = None
    letters = [i for i, ch in enumerate(code) if ch.islower() and ch in KEYS_NEARBY and 3 < i < n - 3]
    if allow_typo and letters and rng.random() < TYPO_CHANCE:
        i = rng.choice(letters)
        typo = {"index": i, "char": KEYS_NEARBY[code[i]], "hold": TYPO_HOLD}
    extra = TYPO_HOLD if typo else 0
    keys = n + (2 if typo else 0)
    if t0 + keys / cps + extra > end - 0.2:          # very short scene: type faster rather than overrun
        cps = keys / max(end - 0.2 - t0 - extra, 0.3)
    t1 = t0 + keys / cps + extra
    return {"start": round(t0, 3), "end": round(t1, 3), "cps": round(cps, 3), "typo": typo}


def keystroke_times(typing: dict, code: str) -> list[float]:
    """When each audible key press happens (spaces/newlines are quiet), matching the renderer's maths."""
    times, t, cps = [], typing["start"], typing["cps"]
    typo = typing.get("typo")
    for i, ch in enumerate(code):
        if typo and i == typo["index"]:
            times.append(t)                         # the wrong key
            t += 1 / cps + typo["hold"]
            times.append(t)                         # backspace
            t += 1 / cps
        if not ch.isspace():
            times.append(t)
        t += 1 / cps
    return [round(x, 3) for x in times]


def code_lines(script: dict, visual: dict) -> list[list[tuple[str, str]]]:
    """Highlighted lines exactly as the renderer shows them: [[(text, colour), ...], ...]."""
    return _code_lines(visual["code"], visual.get("language", script.get("language", "python")))


def code_text(script: dict, visual: dict) -> str:
    return "\n".join("".join(text for text, _ in line) for line in code_lines(script, visual))


_WORDS: list[dict] = []          # word timings of the script being built (set in build)


def longest_pause(s: float, e: float, after: float = 0.0, min_len: float = 1.0):
    """Longest silence between spoken words inside [max(s, after), e] - where a countdown fits."""
    inside = [w for w in _WORDS if s - 0.05 <= w["start"] < e]
    best = None
    # gaps: before the first word, between words, after the last word
    points = sorted([(w["start"], w["end"]) for w in inside])
    cursor = max(s, after)
    for a, b in points + [(e, e)]:
        gap = (cursor, a)
        if gap[1] - gap[0] >= min_len and (best is None or gap[1] - gap[0] > best[1] - best[0]):
            best = gap
        cursor = max(cursor, b)
    return best


# ---------- per-scene timing (each returns extra keys for the scene entry, and appends (sfx, time) cues) ----------

def _lines_schedule(n: int, start: float, end: float, max_gap: float = 0.32) -> list[float]:
    """When each of n output/log lines appears, spread over the window but never slower than max_gap."""
    if n == 0:
        return []
    gap = min(max_gap, max(end - start, 0.2) / n)
    return [round(start + k * gap, 3) for k in range(n)]


def is_error(line: str) -> bool:
    low = line.lower()
    return any(w in low for w in ("error", "traceback", "exception", "failed", "fatal", "timeout", "500 "))


def _code_timer(script, visual, s, e, rng, sfx):
    pause = None
    if visual.get("countdown"):                       # spot-the-bug: the code must be fully typed before the
        n = int(visual["countdown"])                  # narration's thinking pause starts
        pause = longest_pause(s, e, after=s + 0.6, min_len=min(n, 2) - 0.2)
    long = is_long(script)
    cps = LONG_CPS if long else (CPS_MIN, CPS_MAX)
    if pause:
        typing = _typing(code_text(script, visual), s, max(pause[0] - 0.15, s + 1.2), rng, share=1.0, cps_range=cps)
    else:
        typing = _typing(code_text(script, visual), s, e, rng, share=0.6 if long else MAX_TYPE_SHARE, cps_range=cps)
    out = {"typing": typing}
    t = typing["end"]
    if visual.get("run") is not None:
        lines = str(visual["run"]).splitlines() or [""]
        click = t + 1.0                                # cursor travels ~0.7 s to the Run button, then clicks
        times = _lines_schedule(len(lines), click + 0.35, min(e - 1.0, click + 0.35 + 0.3 * len(lines)), 0.3)
        err = next((times[k] for k, ln in enumerate(lines) if is_error(ln)), None)
        out["run"] = {"cursor": round(t + 0.3, 3), "click": round(click, 3), "lines": times, "error": err}
        sfx.append(("click", click))
        sfx.append(("click", click + 0.06))
        if err is not None:
            sfx.append(("error", err))
        t = (times[-1] if times else click) + 0.5
    if visual.get("countdown"):
        n = int(visual["countdown"])
        gap = longest_pause(s, e, after=t + 0.1, min_len=min(n, 2) - 0.2)
        c0 = gap[0] + 0.1 if gap else t + 0.2
        c1 = min(c0 + n, gap[1] if gap else e - 1.2)
        out["countdown"] = {"start": round(c0, 3), "end": round(c1, 3), "n": n}
        for k in range(n):
            if c0 + k < c1:
                sfx.append(("tick", c0 + k))
        sfx.append(("ding", c1))
        t = c1
    steps = _line_steps(script, visual, s, typing)
    if steps:                                         # narrated line by line: no camera push, the lines light up
        out["steps"] = steps
    focus_start, focus_end = t + 0.25, e - 0.6
    out["focus"] = None if steps else {"start": round(focus_start, 3), "end": round(max(focus_end, focus_start + 0.8), 3)} \
        if focus_end - focus_start >= 0.8 else None
    if visual.get("mark"):
        out["mark_at"] = round((focus_start + 0.35) if out["focus"] else t + 0.2, 3)
        if out.get("countdown"):                       # the reveal: mark the bug right as the countdown ends
            out["mark_at"] = round(out["countdown"]["end"] + 0.15, 3)
        sfx.append(("scribble", out["mark_at"]))
    return out


_STEP_TAGS: dict = {}     # scene index -> [(absolute time, [lines])], filled in build() from [line N] markers
_SCENE_INDEX = [0]


def _line_steps(script, visual, s, typing) -> list[dict]:
    """[line N] markers in this scene's narration -> when each line lights up. Never before it's typed."""
    tags = _STEP_TAGS.get(_SCENE_INDEX[0]) or []
    if not tags:
        return []
    code = code_text(script, visual)
    line_end_char = []                                # chars typed when line k is complete (newline = 1 char)
    total = 0
    for line in code.split("\n"):
        total += len(line)
        line_end_char.append(total)
        total += 1
    extra = typing["typo"]["hold"] + 2 / typing["cps"] if typing.get("typo") else 0
    steps = []
    for t, lines in tags:
        ready = max([typing["start"] + line_end_char[min(n, len(line_end_char)) - 1] / typing["cps"] + extra
                     for n in lines] or [s])
        steps.append({"at": round(max(t, ready + 0.1), 3), "lines": lines})
    return steps


def _compare_timer(script, visual, s, e, rng, sfx):
    swap = s + (e - s) * 0.42
    sfx.append(("whoosh", swap + 0.35))
    return {"swap": round(swap, 3)}                    # strike-through at swap, fix slides in ~0.45 s later


def _alert_timer(script, visual, s, e, rng, sfx):
    alerts = visual.get("alerts") or []
    times = [round(s + 0.35 + k * min(0.9, (e - s - 0.8) / max(len(alerts), 1)), 3) for k in range(len(alerts))]
    for t in times:
        sfx.append(("buzz", t))
    return {"alert_times": times}


def _graph_timer(script, visual, s, e, rng, sfx):
    pts = visual.get("points") or []
    draw_start, draw_end = s + 0.3, s + 0.3 + (e - s - 0.3) * 0.6
    cross = None
    th = visual.get("threshold")
    if th is not None and len(pts) > 1:
        k = next((k for k, v in enumerate(pts) if v > th), None)
        if k is not None:
            cross = round(draw_start + (draw_end - draw_start) * k / (len(pts) - 1), 3)
            sfx.append(("error", cross))
    return {"draw": [round(draw_start, 3), round(draw_end, 3)], "cross": cross}


def _logs_timer(script, visual, s, e, rng, sfx):
    lines = visual.get("lines") or []
    times = _lines_schedule(len(lines), s + 0.3, s + (e - s) * 0.75, 0.45)
    err = next((times[k] for k, ln in enumerate(lines) if is_error(ln)), None)
    if err is not None:
        sfx.append(("error", err))
    return {"line_times": times, "error": err}


def _terminal_timer(script, visual, s, e, rng, sfx):
    cmd = str(visual.get("command", ""))
    typing = _typing(cmd, s, s + min(2.5, (e - s) * 0.5), rng, allow_typo=False)
    lines = str(visual.get("output", "")).splitlines()
    t0 = typing["end"] + 0.35
    times = _lines_schedule(len(lines), t0, s + (e - s) * 0.85, 0.3)
    err = next((times[k] for k, ln in enumerate(lines) if is_error(ln)), None)
    sfx.append(("click", typing["end"] + 0.12))        # Enter
    if err is not None:
        sfx.append(("error", err))
    return {"typing": typing, "line_times": times, "error": err}


def _quiz_timer(script, visual, s, e, rng, sfx):
    """Code + question, options pop in, countdown in the narration's pause, then the answer lights up."""
    opts = visual.get("options") or []
    appear = [round(s + 0.7 + k * 0.25, 3) for k in range(len(opts))]
    ready = (appear[-1] if appear else s + 0.7) + 0.3
    n = int(visual.get("countdown", 3))
    gap = longest_pause(s, e, after=ready, min_len=min(n, 2) - 0.2)
    c0 = gap[0] + 0.1 if gap else ready
    c1 = min(c0 + n, gap[1] if gap else e - 1.5)
    for t in appear:
        sfx.append(("click", t))
    for k in range(n):
        if c0 + k < c1:
            sfx.append(("tick", c0 + k))
    sfx.append(("ding", c1))
    return {"options_at": appear, "countdown": {"start": round(c0, 3), "end": round(c1, 3), "n": n}, "reveal": round(c1, 3)}


def _race_timer(script, visual, s, e, rng, sfx):
    """Two versions race: both timers start together; the fast one finishes early, the slow one at the end."""
    left, right = visual.get("left", {}), visual.get("right", {})
    ms = [float(left.get("ms", 1)), float(right.get("ms", 1))]
    go = s + 0.8
    slow_end = max(e - 0.9, go + 1.0)
    span = slow_end - go
    ends = [go + max(0.45, span * m / max(ms)) for m in ms]
    fast = 0 if ms[0] < ms[1] else 1
    sfx.append(("click", go))
    sfx.append(("ding", ends[fast]))
    sfx.append(("error", ends[1 - fast]))
    return {"go": round(go, 3), "finish": [round(x, 3) for x in ends], "fast": fast}


def _assignment_timer(script, visual, s, e, rng, sfx):
    """Questions land roughly as each one is read out: spread over the scene by question length."""
    qs = [str(q) for q in visual.get("questions") or []]
    total = sum(len(q) for q in qs) or 1
    span = max(e - s - 1.5, 0.5)
    times, done = [], 0
    for q in qs:
        times.append(round(s + 0.8 + span * done / total, 3))
        done += len(q)
    for t in times:
        sfx.append(("click", t))
    return {"question_times": times}


SCENE_TIMERS = {"assignment": _assignment_timer, "code": _code_timer, "compare": _compare_timer, "alert": _alert_timer,
                "graph": _graph_timer, "logs": _logs_timer, "terminal": _terminal_timer,
                "quiz": _quiz_timer, "race": _race_timer}


def _tag_times(script: dict, words: list[dict]) -> dict:
    """When each [line N] marker is reached: the start of the first word spoken after it.
    Same letter-matching as assemble.scene_starts, so it survives TTS splitting words differently."""
    if not words:
        return {}
    pos = len(_norm(clean(script["hook"])))
    word_offsets, cum = [], 0
    for w in words:
        word_offsets.append(cum)
        cum += len(_norm(w["word"]))
    scenes = get_scenes(script)
    total = pos + sum(len(_norm(clean(sc["say"]))) for sc in scenes)
    scale = cum / total if total else 1
    out = {}
    for i, sc in enumerate(scenes):
        for before, lines in line_tags(sc["say"]):
            target = (pos + before) * scale
            idx = next((k for k, o in enumerate(word_offsets) if o >= target - 0.5), len(words) - 1)
            out.setdefault(i, []).append((words[idx]["start"], lines))
        pos += len(_norm(clean(sc["say"])))
    return out


def build(script_id: str) -> dict:
    script = get_script(script_id)
    out = job_dir(script_id)
    words = json.loads((out / "words.json").read_text(encoding="utf-8"))
    duration = (words[-1]["end"] if words else 3.0) + TAIL + 0.2
    global _WORDS
    _WORDS = words
    t_hook = hook_end(script, words)
    starts = scene_starts(script, words, t_hook)
    ends = starts[1:] + [duration]
    rng = random.Random(script_id)                  # same script -> same typo, every render
    _STEP_TAGS.clear()
    _STEP_TAGS.update(_tag_times(script, words))

    scenes = []
    for i, (scene, s, e) in enumerate(zip(get_scenes(script), starts, ends)):
        visual = scene["visual"]
        kind = visual.get("type", "code")
        entry = {"index": i, "type": kind, "start": round(s, 3), "end": round(e, 3), "sfx": []}
        _SCENE_INDEX[0] = i
        builder = SCENE_TIMERS.get(kind)
        if builder:
            entry.update(builder(script, visual, s, e, rng, entry["sfx"]))
        scenes.append(entry)
    return {"duration": round(duration, 3), "hook_end": round(t_hook, 3), "scenes": scenes}


def click_times(script_id: str, timeline: dict) -> list[float]:
    """Typing key clicks: code scenes and terminal commands."""
    script = get_script(script_id)
    times = []
    for scene, entry in zip(get_scenes(script), timeline["scenes"]):
        if entry["type"] == "code":
            times += keystroke_times(entry["typing"], code_text(script, scene["visual"]))
        elif entry["type"] == "terminal":
            times += keystroke_times(entry["typing"], str(scene["visual"].get("command", "")))
    return times


def sfx_cues(timeline: dict) -> list[tuple[str, float]]:
    return [(name, t) for entry in timeline["scenes"] for name, t in entry.get("sfx", [])]
