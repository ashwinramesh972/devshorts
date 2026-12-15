"""Script validation - the input contract for a script, checked in one place.

Used by the dashboard when you paste a batch; returns readable errors instead of crashing mid-render.
"""
import re

from src.speech import clean, line_tags, unknown_tags
from src.speech import clean as speech_clean
from src.voice import SERIES_VOICES

VISUAL_FIELDS = {"code": ["code"], "compare": ["before", "after"], "text": ["text"],
                 # animated renderer (default); DEVSHORTS_RENDERER=classic shows a text card instead
                 "alert": ["alerts"], "graph": ["points"], "logs": ["lines"], "terminal": ["command"],
                 "quiz": ["question", "options"], "race": ["left", "right"],
                 # long videos only (16:9 lessons)
                 "chapter": ["title"], "assignment": ["questions"]}
LONG_ONLY = {"chapter", "assignment"}
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SHORT_WORDS, LONG_WORDS = 140, 4000
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}$")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")


def validate(script: dict) -> list[str]:
    """Return a list of problems with one script (empty list = valid)."""
    if not isinstance(script, dict):
        return ["each script must be a JSON object"]
    errors = []
    long = str(script.get("format", "short")).lower() == "long"
    if script.get("format", "short") not in ("short", "long"):
        errors.append("'format' must be \"short\" or \"long\"")
    if long:
        if not script.get("scenes"):
            errors.append("long videos need 'scenes'")
        if script.get("day") is not None and str(script["day"]).lower() not in DAYS:
            errors.append(f"'day' must be one of: {', '.join(DAYS)}")
        if script.get("week") is not None and not isinstance(script["week"], int):
            errors.append("'week' must be a number, e.g. 1")
    sid = script.get("id", "")
    if not ID_PATTERN.match(str(sid)):
        errors.append(f"id {sid!r}: use lowercase letters, digits and dashes (e.g. py-generators-006)")
    for field in ("title", "hook"):
        if not str(script.get(field, "")).strip():
            errors.append(f"missing '{field}'")
    if script.get("series", "concept") not in SERIES_VOICES:
        errors.append(f"series must be one of: {', '.join(SERIES_VOICES)}")

    hook_text = script.get("hook_text")
    if hook_text is not None:
        n = len(str(hook_text).split())
        if not str(hook_text).strip() or n > 6:
            errors.append("'hook_text' is the on-screen headline: 1-6 words (e.g. \"CHECKOUT IS DOWN\")")
        elif speech_clean(str(hook_text)).lower() == speech_clean(script.get("hook", "")).lower():
            errors.append("'hook_text' should use different words from the spoken 'hook'")
    spoken = [script.get("hook", "")]
    if script.get("scenes"):
        for i, scene in enumerate(script["scenes"]):
            if not str(scene.get("say", "")).strip():
                errors.append(f"scene {i}: missing 'say'")
            spoken.append(scene.get("say", ""))
            visual = scene.get("visual") or {}
            kind = visual.get("type", "code")
            if kind not in VISUAL_FIELDS:
                errors.append(f"scene {i}: visual type must be one of: {', '.join(VISUAL_FIELDS)}")
                continue
            if kind in LONG_ONLY and not long:
                errors.append(f"scene {i}: '{kind}' is for long videos - add \"format\": \"long\"")
            if kind == "assignment":
                qs = visual.get("questions")
                if not (isinstance(qs, list) and 1 <= len(qs) <= 5 and all(str(q).strip() for q in qs)):
                    errors.append(f"scene {i}: assignment needs 'questions': a list of 1-5 questions")
            for field in VISUAL_FIELDS[kind]:
                if not str(visual.get(field, "")).strip():
                    errors.append(f"scene {i}: '{kind}' visual needs '{field}'")
            if kind == "graph" and not all(isinstance(v, (int, float)) for v in visual.get("points") or [0]):
                errors.append(f"scene {i}: graph 'points' must be numbers")
            if kind == "quiz":
                opts = visual.get("options") or []
                if not (2 <= len(opts) <= 4) or not isinstance(visual.get("answer"), int) \
                        or not 0 <= visual["answer"] < len(opts):
                    errors.append(f"scene {i}: quiz needs 2-4 'options' and 'answer' = index of the right one (0 = first)")
            if kind == "race":
                for side in ("left", "right"):
                    v = visual.get(side) or {}
                    if not (isinstance(v, dict) and v.get("code") and isinstance(v.get("ms"), (int, float))):
                        errors.append(f"scene {i}: race '{side}' needs 'code' and 'ms' (its time in milliseconds)")
            tags = line_tags(str(scene.get("say", "")))
            if tags:
                if kind != "code":
                    errors.append(f"scene {i}: [line N] markers only work in 'code' scenes")
                else:
                    n_lines = len(str(visual.get("code", "")).splitlines())
                    bad_lines = sorted({n for _, ls in tags for n in ls if n > n_lines})
                    if bad_lines:
                        errors.append(f"scene {i}: [line {bad_lines[0]}] but the code has only {n_lines} lines")
            mark = visual.get("mark")
            if mark is not None and not (isinstance(mark, dict) and isinstance(mark.get("line"), int)):
                errors.append(f"scene {i}: 'mark' needs a line number, e.g. {{\"line\": 2, \"note\": \"shared!\"}}")
    else:
        if not str(script.get("narration", "")).strip() or not str(script.get("code", "")).strip():
            errors.append("needs either 'scenes', or both 'narration' and 'code'")
        spoken.append(script.get("narration", ""))

    if any(EMOJI.search(str(text)) for text in spoken):
        errors.append("remove emojis from the spoken text - the voice can't read them")
    bad = [tag for text in spoken for tag in unknown_tags(str(text))]
    if bad:
        errors.append(f"unknown markup {', '.join(sorted(set(bad)))} - use [pause], [pause 1.2], "
                      f"[chuckle], [laugh], [sigh] or [cough]")
    words = sum(len(clean(str(t)).split()) for t in spoken)
    if long and words > LONG_WORDS:
        errors.append(f"{words} spoken words - too long (max {LONG_WORDS}, about 25 minutes)")
    elif not long and words > SHORT_WORDS:
        errors.append(f"{words} spoken words - too long for a Short (aim for 70-100)")
    return errors
