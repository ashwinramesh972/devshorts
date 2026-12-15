"""Stage: metadata. Writes jobs/<id>/metadata.txt - copy-paste ready for YouTube Studio.

Until our API project passes Google's audit, API uploads get locked as private,
so we upload by hand in YouTube Studio / the YouTube app. This file makes that a 2-minute job.
Run on its own:  python -m src.metadata py-decorators-001
"""
import sys

from src.job_queue import get_script, job_dir

TITLE_LIMIT = 100        # YouTube's hard limit
DESCRIPTION_LIMIT = 5000
SERIES_HASHTAGS = {
    "concept": ["#python", "#coding", "#programming"],
    "incident": ["#backend", "#devops", "#programming"],
}


CHECKLIST = [
    "Watched the whole video - facts and code checked against the sources",
    "Audience: 'No, it's not made for kids'",
    "Altered/synthetic content: YouTube asks only for realistic AI people/events - review the setting",
]


def _stamp(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def chapters(script: dict) -> list[tuple[float, str]]:
    """YouTube chapters for a long video: 0:00 intro + one line per chapter card (needs the voice stage done)."""
    from src import timeline
    try:
        tl = timeline.build(script["id"])
    except FileNotFoundError:
        return []
    out = [(0.0, "Intro")]
    for scene, entry in zip(script.get("scenes", []), tl["scenes"]):
        if scene["visual"].get("type") == "chapter":
            out.append((entry["start"], scene["visual"]["title"]))
    return out


def build_long(script: dict) -> dict:
    tags = script.get("tags", [])
    hashtags = list(dict.fromkeys(h.lower() for h in SERIES_HASHTAGS.get(script.get("series", "concept"), [])
                                  + [f"#{t.replace(' ', '')}" for t in tags]))
    lines = [script["hook"], ""]
    if script.get("summary"):
        lines += [script["summary"], ""]
    marks = chapters(script)
    if len(marks) >= 4:                     # YouTube needs 3+ chapters after 0:00 to show them
        lines += ["Chapters:"] + [f"{_stamp(t)} {name}" for t, name in marks] + [""]
    assignment = next((s["visual"]["questions"] for s in script.get("scenes", [])
                       if s["visual"].get("type") == "assignment"), None)
    if assignment:
        lines += ["Assignment - answer before the next video:"] + [f"{i}. {q}" for i, q in enumerate(assignment, 1)] + [""]
    if script.get("sources"):
        lines += ["Learn more:"] + script["sources"] + [""]
    lines += ["Narrated with an AI voice.", "", " ".join(hashtags)]
    return {"title": script["title"][:TITLE_LIMIT], "description": "\n".join(lines)[:DESCRIPTION_LIMIT],
            "tags": ", ".join(tags)}


def build(script: dict) -> dict:
    from src.settings import is_long
    if is_long(script):
        return build_long(script)
    series = script.get("series", "concept")
    tags = script.get("tags", [])

    title = script["title"]
    if len(title) + len(" #shorts") <= TITLE_LIMIT:
        title += " #shorts"

    hashtags = ["#shorts"] + SERIES_HASHTAGS.get(series, []) + [f"#{t.replace(' ', '')}" for t in tags]
    hashtags = list(dict.fromkeys(h.lower() for h in hashtags))  # dedupe, keep order

    lines = [script["hook"], "", script["title"] + " - explained in under a minute."]
    if script.get("sources"):
        lines += ["", "Learn more:"] + script["sources"]
    lines += ["", "Narrated with an AI voice.", "", " ".join(hashtags)]
    description = "\n".join(lines)[:DESCRIPTION_LIMIT]

    return {"title": title[:TITLE_LIMIT], "description": description, "tags": ", ".join(tags)}


def run(script_id: str) -> None:
    script = get_script(script_id)
    out = job_dir(script_id)
    meta = build(script)
    text = (
        f"TITLE\n{meta['title']}\n\n"
        f"DESCRIPTION\n{meta['description']}\n\n"
        f"TAGS\n{meta['tags']}\n\n"
        "CHECKLIST BEFORE PUBLISHING\n"
        + "".join(f"[ ] {item}\n" for item in CHECKLIST)
        + f"[ ] After publishing: python run.py published {script_id}\n"
    )
    (out / "metadata.txt").write_text(text, encoding="utf-8")
    print(f"metadata: {out / 'metadata.txt'}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m src.metadata <script_id>")
    run(sys.argv[1])
