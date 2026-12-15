"""Stage: assemble (animated renderer). Same output as src/assemble.py - jobs/<id>/final.mp4 - but drawn by
Remotion (renderer/, React): kinetic hook, typing code with the odd typo, camera push on the highlighted line,
branded frame with a live 1AM clock, word-highlight captions.

Default renderer. Use the old still-card renderer instead with DEVSHORTS_RENDERER=classic in .env
Run on its own: python -m src.render_remotion <script_id>
Optional .env:  DEVSHORTS_HANDLE=@yourhandle       shown under the clock
                DEVSHORTS_RENDER_CONCURRENCY=1     frames rendered in parallel (more = faster, more RAM)
                DEVSHORTS_BROWSER=/usr/bin/google-chrome   use an installed Chrome instead of Remotion's download
"""
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from src import speech, timeline
from src.settings import is_long
from src.timeline import is_error
from src.job_queue import get_script, job_dir
from src.visuals import SERIES_ACCENT, SERIES_LABEL, _code_lines, get_scenes

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
RENDERER = ROOT / "renderer"
FILENAMES = {"python": "main.py", "javascript": "app.js", "js": "app.js", "typescript": "app.ts", "ts": "app.ts",
             "jsx": "App.jsx", "sql": "query.sql", "bash": "script.sh", "sh": "script.sh", "json": "data.json",
             "go": "main.go", "java": "Main.java", "rust": "main.rs", "html": "index.html", "css": "styles.css"}


def _filename(visual: dict, lang: str) -> str:
    return visual.get("filename") or FILENAMES.get(lang, f"snippet.{lang}")


def _level(line: str) -> str:
    low = line.lower()
    if is_error(line):
        return "error"
    if "warn" in low or "slow" in low:
        return "warn"
    return "info"


def _output(text) -> list[dict]:
    return [{"text": ln, "error": is_error(ln)} for ln in str(text).splitlines()]


def _diff(before: list, after: list) -> list[dict]:
    """Line diff for the animated swap: rows of {"kind": same|del|add, "tokens": [...]}."""
    plain = lambda lines: ["".join(t for t, _ in ln) for ln in lines]
    rows = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, plain(before), plain(after)).get_opcodes():
        if op == "equal":
            rows += [{"kind": "same", "tokens": ln} for ln in before[i1:i2]]
        else:
            rows += [{"kind": "del", "tokens": ln} for ln in before[i1:i2]]
            rows += [{"kind": "add", "tokens": ln} for ln in after[j1:j2]]
    return rows


def _label(script: dict) -> str:
    """Header pill: the series for Shorts; track + topic for long lessons ("PYTHON · 1.1")."""
    series = script.get("series", "concept")
    if is_long(script) and script.get("track"):
        return " · ".join(str(x) for x in (script["track"], script.get("topic")) if x).upper()
    return SERIES_LABEL.get(series, series.upper())


def composition(script: dict) -> str:
    return "Long" if is_long(script) else "Short"


def build_props(script_id: str) -> dict:
    script = get_script(script_id)
    out = job_dir(script_id)
    series = script.get("series", "concept")
    lang = script.get("language", "python")
    tl = timeline.build(script_id)

    all_scenes = get_scenes(script)
    chapter_titles = [s["visual"]["title"] for s in all_scenes if s["visual"].get("type") == "chapter"]
    scenes, heading, chapter_no = [], None, 0
    for scene, entry in zip(all_scenes, tl["scenes"]):
        v = scene["visual"]
        vlang = v.get("language", lang)
        kind = entry["type"]
        if kind == "code":
            visual = {"lines": timeline.code_lines(script, v), "highlight": v.get("highlight", []),
                      "filename": _filename(v, vlang), "label": v.get("label"),
                      "run": _output(v["run"]) if v.get("run") is not None else None,
                      "mark": v.get("mark"), "prompt": v.get("prompt")}
        elif kind == "compare":
            before, after = _code_lines(v["before"], vlang), _code_lines(v["after"], vlang)
            visual = {"before_lines": before, "after_lines": after, "diff": _diff(before, after),
                      "before_label": v.get("before_label"), "after_label": v.get("after_label"),
                      "filename": _filename(v, vlang)}
        elif kind == "alert":
            visual = {"alerts": [{"app": a.get("app", "prod-monitor"), "text": a.get("text", ""),
                                  "time": a.get("time", "now")} for a in v.get("alerts", [])],
                      "clock": v.get("clock", "1:07")}
        elif kind == "graph":
            visual = {"points": v["points"], "label": v.get("label", ""), "unit": v.get("unit", ""),
                      "threshold": v.get("threshold")}
        elif kind == "logs":
            visual = {"lines": [{"text": ln, "level": _level(ln)} for ln in v.get("lines", [])],
                      "title": v.get("title", "app.log")}
        elif kind == "terminal":
            visual = {"command": str(v.get("command", "")), "output": _output(v.get("output", "")),
                      "title": v.get("title", "terminal")}
        elif kind == "quiz":
            visual = {"question": v["question"], "options": [str(o) for o in v["options"]], "answer": v.get("answer", 0),
                      "lines": _code_lines(v["code"], vlang) if v.get("code") else [],
                      "filename": _filename(v, vlang)}
        elif kind == "race":
            visual = {side: {"label": v[side].get("label", side.upper()), "ms": v[side]["ms"],
                             "lines": _code_lines(v[side]["code"], v.get("language", vlang))}
                      for side in ("left", "right")}
        elif kind == "chapter":
            chapter_no += 1
            heading = v["title"]
            visual = {"number": chapter_no, "total": len(chapter_titles), "title": v["title"], "sub": v.get("sub"),
                      "chapters": chapter_titles}
        elif kind == "assignment":
            visual = {"questions": [str(q) for q in v["questions"]], "label": v.get("label"),
                      "title": v.get("title"), "footer": v.get("footer")}
        else:
            visual = {"text": v["text"], "sub": v.get("sub")}
        scenes.append({**entry, "visual": visual, "heading": heading})

    return {
        "script": {"id": script_id, "title": script["title"], "hook": speech.clean(script["hook"]),
                   "hook_words": speech.clean(script["hook"]).split(), "series": series,
                   "hook_text": (script.get("hook_text") or "").strip() or None,
                   "label": _label(script), "accent": SERIES_ACCENT.get(series, "#58a6ff"),
                   "language": lang},
        "brand": {"handle": os.getenv("DEVSHORTS_HANDLE", "")},
        "timeline": tl,
        "scenes": scenes,
        "words": json.loads((out / "words.json").read_text(encoding="utf-8")),
        "captions": json.loads((out / "captions.json").read_text(encoding="utf-8")),
        "audio": "mix.wav" if (out / "mix.wav").exists() else "voice.mp3",
    }


def ensure_installed() -> Path:
    cli = RENDERER / "node_modules" / ".bin" / "remotion"
    if cli.exists():
        return cli
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found - install Node (nvm install --lts), open a new terminal, and retry")
    print("render: first run - installing the renderer (npm install, one time)...", flush=True)
    cmd = [npm, "install", "--no-audit", "--no-fund", "--fetch-timeout=600000", "--fetch-retries=5"]
    if subprocess.run(cmd, cwd=RENDERER).returncode != 0:
        raise RuntimeError("npm install failed (usually a slow/flaky connection). Retry by hand, it resumes:\n"
                           f"  cd {RENDERER} && npm {' '.join(cmd[1:])}\n"
                           "then run only the last step:  python -m src.assemble <script_id>")
    return cli


def run(script_id: str, on_progress: Callable[[float, float | None], None] | None = None) -> None:
    out = job_dir(script_id)
    props = build_props(script_id)
    props_file = out / "props.json"
    props_file.write_text(json.dumps(props), encoding="utf-8")
    final = out / "final.mp4"
    tmp = out / "final.part.mp4"

    comp = composition(get_script(script_id))
    cmd = [str(ensure_installed()), "render", "src/index.jsx", comp, str(tmp),
           f"--props={props_file}", f"--public-dir={out}",
           f"--concurrency={os.getenv('DEVSHORTS_RENDER_CONCURRENCY', '1')}"]
    if os.getenv("DEVSHORTS_BROWSER"):
        cmd.append(f"--browser-executable={os.getenv('DEVSHORTS_BROWSER')}")

    print(f"render: {props['timeline']['duration']:.1f}s, {len(props['scenes'])} scene(s) - Remotion ({comp})", flush=True)
    proc = subprocess.Popen(cmd, cwd=RENDERER, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail, last_pct = [], -10
    for line in proc.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-25:]
        m = re.search(r"(Rendered|Encoded) (\d+)/(\d+)", line)
        if m:
            done, total = int(m.group(2)), int(m.group(3))
            frac = done / total * (0.9 if m.group(1) == "Rendered" else 1.0)
            if on_progress:
                on_progress(frac, None)
            pct = int(frac * 100)
            if pct >= last_pct + 10:
                print(f"render: {pct}%", flush=True)
                last_pct = pct
    if proc.wait() != 0:
        raise RuntimeError("Remotion render failed:\n" + "\n".join(tail))
    tmp.replace(final)
    print(f"render: done -> {final}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.render_remotion <script_id>")
    run(sys.argv[1])
