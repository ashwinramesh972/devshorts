"""Speech markup for scripts: pauses and human sounds, so narration sounds like explaining, not reading.

Write these inside "hook" / "say" / "narration":
  [pause]         0.7 s pause          [pause 1.2]  a pause of your own length (0.1-4 s)
  ...             a 0.5 s "let it sink in" pause
  [chuckle] [laugh] [sigh] [cough]   human sounds (cloned voice, turbo model only - stripped elsewhere)
  [line 2] [lines 2-3] [line 0]       long videos, code scenes: highlight that line as the next word is said
                                      ([line 0] clears it) - silent, never spoken

Without any markup you still get natural rhythm: longer pauses after questions and a breath between the
hook and the explanation. Very short lines ("1 AM.") are voiced together with the next sentence - alone,
the voice model drags them out. Want a deliberate pause after one? Write [pause] after it.
"""
import random
import re

SOUND_TAGS = ("laugh", "chuckle", "sigh", "cough")
PAUSE = re.compile(r"\[pause(?:\s+(\d+(?:\.\d+)?))?\]", re.IGNORECASE)
TAG = re.compile(r"\[(" + "|".join(SOUND_TAGS) + r")\]", re.IGNORECASE)
LINE_TAG = re.compile(r"\[lines?\s+(\d+)(?:\s*-\s*(\d+))?\]", re.IGNORECASE)
ANY_BRACKET = re.compile(r"\[[^\]]*\]")
ELLIPSIS = re.compile(r"\.\.\.|…")

DEFAULT_PAUSE = 0.7
ELLIPSIS_PAUSE = 0.5
AFTER = {".": 0.32, "!": 0.38, "?": 0.55}  # pause after a sentence, by how it ends
SHORT_BONUS = 0.15                          # extra beat after a sentence of <= 4 words
HOOK_BONUS = 0.25                           # breath between the hook and the explanation
MAX_CHUNK = 220                             # long sentences split at commas past this
GROUP_CHARS = 170                           # sentences are voiced together up to this length, so they flow
MIN_CHUNK = 40                              # never voice less than this alone: the model drags very short text
                                            # out ("One... A... M") - it gets voiced with the next sentence
JITTER = 0.15                               # pauses vary +-15% so the rhythm never sounds metronomic

# Pacing per format. Shorts: tight and punchy. Long videos (lessons): a teacher's pace - every sentence
# gets its own beat, and there's a breath between scenes so an idea can land before the next one starts.
PROFILES = {
    "short": {"after": AFTER, "short_bonus": SHORT_BONUS, "hook_bonus": HOOK_BONUS, "group_chars": GROUP_CHARS,
              "min_chunk": MIN_CHUNK, "scene_bonus": 0.0},
    "long": {"after": {".": 0.55, "!": 0.6, "?": 0.8}, "short_bonus": 0.2, "hook_bonus": 0.6,
             "group_chars": 0, "min_chunk": 6, "scene_bonus": 0.45},
}


def clean(text: str) -> str:
    """Text without markup - for edge-tts, captions and timing maths."""
    return " ".join(TAG.sub(" ", PAUSE.sub(" ", LINE_TAG.sub(" ", text))).split())


def line_tags(text: str) -> list[tuple[int, list[int]]]:
    """[line N] markers in a scene's text: (letters spoken before it, [line numbers]) - [] means clear."""
    out = []
    for m in LINE_TAG.finditer(text):
        a = int(m.group(1))
        b = int(m.group(2) or a)
        before = len("".join(ch for ch in clean(text[:m.start()]).lower() if ch.isalnum()))
        out.append((before, list(range(a, b + 1)) if a else []))
    return out


def unknown_tags(text: str) -> list[str]:
    """Bracketed words that aren't valid markup (catches typos like [pasue])."""
    return [m for m in ANY_BRACKET.findall(text)
            if not (PAUSE.fullmatch(m) or TAG.fullmatch(m) or LINE_TAG.fullmatch(m))]


def _sentence_gap(sentence: str, p: dict) -> float:
    words = clean(sentence).split()
    end = sentence.rstrip()[-1:] if sentence.strip() else "."
    gap = p["after"].get(end, p["after"]["."])
    if 0 < len(words) <= 4:
        gap += p["short_bonus"]
    return gap


def _split_long(sentence: str) -> list[str]:
    parts = []
    while len(sentence) > MAX_CHUNK and ", " in sentence[:MAX_CHUNK]:
        cut = sentence.rfind(", ", 0, MAX_CHUNK) + 1
        parts.append(sentence[:cut].strip())
        sentence = sentence[cut:].strip()
    return parts + ([sentence] if sentence else [])


def plan(text: str, keep_sound_tags: bool = True, profile: str = "short") -> list[dict]:
    """Text -> [{"text": chunk to speak, "gap": pause after it in seconds}, ...]."""
    p = PROFILES[profile]
    text = LINE_TAG.sub(" ", text)                    # highlight markers are silent
    if not keep_sound_tags:
        text = TAG.sub(" ", text)
    chunks = []
    # 1. hard pauses: [pause] markers and ellipses cut the text into segments
    pos = 0
    pieces = []
    for m in re.finditer(PAUSE.pattern + "|" + ELLIPSIS.pattern, text, re.IGNORECASE):
        if m.group(0).startswith("["):
            secs = float(m.group(1)) if m.group(1) else DEFAULT_PAUSE
            pieces.append((text[pos:m.start()], min(max(secs, 0.1), 4.0)))
        else:
            pieces.append((text[pos:m.start()] + "...", ELLIPSIS_PAUSE))
        pos = m.end()
    pieces.append((text[pos:], None))

    # 2. inside each segment: group sentences into chunks the model voices in one go (natural flow between
    #    them); a pause we add ourselves only goes at chunk ends
    for segment, hard_gap in pieces:
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", segment.strip()) if clean(s).strip(" .")]
        parts = [p for sentence in sentences for p in _split_long(sentence)]
        group: list[str] = []
        for k, part in enumerate(parts):
            group.append(part)
            nxt = parts[k + 1] if k + 1 < len(parts) else None
            text = " ".join(group)
            # break after a question (a real beat) - but only once the chunk is long enough to sound natural
            beat = part.rstrip().endswith("?") and len(clean(text)) >= p["min_chunk"]
            too_short = len(clean(text)) < p["min_chunk"]
            if nxt is None or beat or (not too_short and len(text) + 1 + len(nxt) > p["group_chars"]):
                gap = _sentence_gap(part, p) if part.rstrip()[-1:] in ".!?" else 0.12
                fixed = nxt is None and hard_gap is not None
                if fixed:
                    gap = max(gap, hard_gap)
                chunks.append({"text": " ".join(text.split()), "gap": gap, "fixed": fixed})
                group = []
        if not sentences and hard_gap is not None and chunks:   # pause marker with no text before it
            chunks[-1]["gap"] = max(chunks[-1]["gap"], hard_gap)
            chunks[-1]["fixed"] = True
    rng = random.Random(text)
    for c in chunks:                                  # natural pauses vary; ones you wrote stay exact
        factor = 1.0 if c.pop("fixed", False) else rng.uniform(1 - JITTER, 1 + JITTER)
        c["gap"] = round(c["gap"] * factor, 2)
    return chunks


def plan_script(hook: str, narration, keep_sound_tags: bool = True, profile: str = "short",
                leads: list[float] | None = None) -> list[dict]:
    """Hook + narration. Pass narration as a list of scene texts: each scene starts a fresh chunk, so scene
    cuts land on a real pause and their timing is exact.
    leads[i]: extra silence before scene i is spoken (long videos: time to read new code before it's explained)."""
    p = PROFILES[profile]
    hook_chunks = plan(hook, keep_sound_tags)         # the cold open stays punchy, whatever the format
    if hook_chunks:
        hook_chunks[-1]["gap"] = round(hook_chunks[-1]["gap"] + p["hook_bonus"], 2)
    parts = [narration] if isinstance(narration, str) else list(narration)
    chunks = hook_chunks
    for i, text in enumerate(parts):
        if chunks:                                    # the pause before scene i
            extra = (p["scene_bonus"] if i else 0.0) + (leads[i] if leads and i < len(leads) else 0.0)
            chunks[-1]["gap"] = round(chunks[-1]["gap"] + extra, 2)
        chunks = chunks + plan(text, keep_sound_tags, profile)
    return chunks


def scene_leads(scenes: list[dict], profile: str = "short") -> list[float]:
    """Long videos: silence at the start of each scene so the screen speaks first - new code gets read
    before it's explained. The scene appears at the start of this silence (see assemble.scene_starts)."""
    if profile != "long":
        return [0.0] * len(scenes)
    leads = []
    for scene in scenes:
        v = scene.get("visual") or {}
        kind = v.get("type", "code")
        lines = len(str(v.get("code") or v.get("after") or "").splitlines())
        if kind in ("code", "compare"):
            leads.append(min(1.0 + 0.15 * lines, 2.5))
        elif kind == "quiz":
            leads.append(min(1.2 + 0.1 * lines, 2.2))
        elif kind == "chapter":
            leads.append(0.4)
        elif kind in ("terminal", "graph", "logs", "alert", "race", "assignment"):
            leads.append(0.8)
        else:
            leads.append(0.3)
    return leads
