"""Stage: job queue. Reads/writes queue/scripts.json and owns the jobs/<id>/ folders."""
import json
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE_FILE = ROOT / "queue" / "scripts.json"
JOBS_DIR = ROOT / "jobs"

# The dashboard renders in a background thread while requests also edit the queue,
# so every read-modify-write goes through this lock.
_lock = threading.RLock()


def load_queue() -> list[dict]:
    return json.loads(QUEUE_FILE.read_text(encoding="utf-8"))


def save_queue(items: list[dict]) -> None:
    # write to a temp file, then swap: a crash mid-write can never leave a half-written queue
    tmp = QUEUE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(QUEUE_FILE)


def get_script(script_id: str) -> dict:
    for item in load_queue():
        if item["id"] == script_id:
            return item
    raise KeyError(f"No script with id {script_id!r} in {QUEUE_FILE}")


def next_pending() -> dict | None:
    return next((s for s in load_queue() if s.get("status") == "pending"), None)


def set_status(script_id: str, status: str, **extra) -> None:
    with _lock:
        items = load_queue()
        for item in items:
            if item["id"] == script_id:
                item["status"] = status
                item.update(extra)
                save_queue(items)
                return
    raise KeyError(script_id)


def add_scripts(new: list[dict]) -> list[str]:
    """Append scripts with status 'pending'. Caller validates first. Returns the added ids."""
    with _lock:
        items = load_queue()
        existing = {s["id"] for s in items}
        added = []
        for script in new:
            if script["id"] in existing:
                raise ValueError(f"id {script['id']!r} already exists in the queue")
            script["status"] = "pending"
            items.append(script)
            existing.add(script["id"])
            added.append(script["id"])
        save_queue(items)
        return added


def job_dir(script_id: str) -> Path:
    path = JOBS_DIR / script_id
    path.mkdir(parents=True, exist_ok=True)
    return path
