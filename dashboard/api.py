"""DevShorts dashboard API (Flask). Thin layer over the same pipeline the CLI uses.

Run from the devshorts folder:   python -m dashboard.api      -> http://localhost:5000
In dev, the React app (dashboard/web) runs on :5173 and proxies /api here.
After `npm run build`, this server also serves the built React app, so one command is enough.

Endpoints
  GET  /api/scripts                 queue with status + whether a video exists
  POST /api/scripts                 add one script or a list (validated)
  GET  /api/scripts/<id>            full script
  POST /api/scripts/<id>/render     start rendering in the background (one at a time)
  GET  /api/render                  current/last render job: state, stage, error
  GET  /api/scripts/<id>/video      final.mp4 (supports seeking)
  GET  /api/scripts/<id>/metadata   title / description / tags / checklist
  POST /api/scripts/<id>/published  mark as published
  POST /api/batch                   render many, one after another: {"format": "long"|"short", "ids": [...]?}
                                    (no ids = every script of that format with no video yet, not published)
  GET  /api/batch                   the batch: each item waiting / rendering / done / failed, with times
  POST /api/batch/stop              finish the current video, then stop
  POST /api/batch/retry             start a new batch with the failed ones
"""
import json
import threading
import time
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory

from run import STAGES, StageError, run_pipeline
from src import metadata
from src.job_queue import JOBS_DIR, add_scripts, get_script, load_queue, set_status
from src.schema import validate
from src.settings import is_long
from src.speech import clean

WEB_DIST = Path(__file__).resolve().parent / "web" / "dist"
app = Flask(__name__, static_folder=None)

# One render at a time: video encoding already uses every CPU core.
_job_lock = threading.Lock()
job = {"id": None, "state": "idle", "stage": None, "progress": None, "eta": None,
       "error": None, "started": None, "finished": None}


BATCH_FILE = JOBS_DIR / "_last_batch.json"     # survives a restart, so you can see what happened while away
batch = {"state": "idle", "format": None, "items": [], "started": None, "finished": None, "stop": False}


def _save_batch() -> None:
    try:
        JOBS_DIR.mkdir(exist_ok=True)
        BATCH_FILE.write_text(json.dumps(batch, indent=1), encoding="utf-8")
    except OSError:
        pass


def _load_batch() -> None:
    if not BATCH_FILE.exists():
        return
    try:
        saved = json.loads(BATCH_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if saved.get("state") in ("running", "stopping"):     # the server stopped mid-batch (restart, crash)
        saved["state"] = "interrupted"
        for item in saved.get("items", []):
            if item["state"] in ("rendering", "waiting"):
                item["state"] = "interrupted" if item["state"] == "rendering" else "waiting"
    saved["stop"] = False
    batch.update(saved)


def _spoken_words(script: dict) -> int:
    parts = [script.get("hook", "")] + [sc.get("say", "") for sc in script.get("scenes", [])] + [script.get("narration", "")]
    return sum(len(clean(str(p)).split()) for p in parts)


def _video_path(script_id: str) -> Path:
    return JOBS_DIR / script_id / "final.mp4"


def _script_or_404(script_id: str) -> dict:
    try:
        return get_script(script_id)
    except KeyError:
        abort(404, description=f"no script '{script_id}'")


@app.errorhandler(404)
@app.errorhandler(400)
@app.errorhandler(409)
def _json_error(err):
    return jsonify(error=err.description), err.code


@app.get("/api/scripts")
def list_scripts():
    rows = []
    for s in load_queue():
        video = _video_path(s["id"])
        rows.append({
            "id": s["id"],
            "title": s["title"],
            "series": s.get("series", "concept"),
            "status": s.get("status", "pending"),
            "scenes": len(s.get("scenes", [])) or 1,
            "format": "long" if is_long(s) else "short",
            "week": s.get("week"), "day": s.get("day"), "track": s.get("track"), "topic": s.get("topic"),
            "words": _spoken_words(s),
            "video_version": int(video.stat().st_mtime) if video.exists() else None,
        })
    return jsonify(rows)


@app.post("/api/scripts")
def create_scripts():
    payload = request.get_json(silent=True)
    if payload is None:
        abort(400, description="body must be valid JSON - one script object or a list of them")
    scripts = payload if isinstance(payload, list) else [payload]
    if not scripts:
        abort(400, description="no scripts in the body")

    problems = {}
    for i, script in enumerate(scripts):
        errs = validate(script)
        if errs:
            key = script.get("id") if isinstance(script, dict) and script.get("id") else f"script #{i + 1}"
            problems[key] = errs
    if problems:
        return jsonify(error="validation failed - nothing was added", problems=problems), 400
    try:
        added = add_scripts(scripts)
    except ValueError as exc:
        abort(409, description=str(exc))
    return jsonify(added=added), 201


@app.get("/api/scripts/<script_id>")
def get_one(script_id):
    return jsonify(_script_or_404(script_id))


def _render_one(script_id: str) -> str | None:
    """Render one script; the caller holds _job_lock. Returns None on success, or the error text."""
    def on_stage(name):
        job.update(stage=name, progress=None, eta=None)

    def on_progress(done, left):
        job.update(progress=round(done, 3), eta=None if left is None else round(left))

    job.update(id=script_id, state="running", stage=None, progress=None, eta=None,
               error=None, started=time.time(), finished=None)
    error = None
    try:
        run_pipeline(script_id, on_stage=on_stage, on_progress=on_progress)
        job.update(state="done", stage=None, progress=None, eta=None)
    except StageError as err:
        error = f"{err.stage}: {err.cause}"
    except Exception as exc:  # anything unexpected still ends the job cleanly
        error = repr(exc)
    if error:
        job.update(state="failed", error=error)
    job["finished"] = time.time()
    return error


def _render_worker(script_id: str) -> None:
    try:
        _render_one(script_id)
    finally:
        _job_lock.release()


@app.post("/api/scripts/<script_id>/render")
def start_render(script_id):
    _script_or_404(script_id)
    if not _job_lock.acquire(blocking=False):
        abort(409, description=f"already rendering '{job['id']}' - wait for it to finish")
    job.update(id=script_id, state="running", stage=None, progress=None, eta=None,
               error=None, started=time.time(), finished=None)
    threading.Thread(target=_render_worker, args=(script_id,), daemon=True).start()
    return jsonify(job), 202


# ---------- batch: render many, strictly one after another ----------

def _batch_worker() -> None:
    try:
        for item in batch["items"]:
            if batch["stop"]:
                break
            if item["state"] != "waiting":
                continue
            _job_lock.acquire()                    # waits if a single render is still running
            try:
                item.update(state="rendering", started=time.time())
                _save_batch()
                error = _render_one(item["id"])
                item.update(state="failed" if error else "done", error=error,
                            seconds=round(time.time() - item["started"]))
            finally:
                _job_lock.release()
            _save_batch()                          # one failure never stops the rest
    finally:
        batch.update(state="stopped" if batch["stop"] else "done", finished=time.time())
        _save_batch()


def _start_batch(fmt: str, ids: list[str]) -> None:
    queue = {s["id"]: s for s in load_queue()}
    batch.update(state="running", format=fmt, started=time.time(), finished=None, stop=False,
                 items=[{"id": i, "title": queue[i]["title"], "words": _spoken_words(queue[i]),
                         "state": "waiting", "error": None, "seconds": None, "started": None} for i in ids])
    _save_batch()
    threading.Thread(target=_batch_worker, daemon=True).start()


@app.post("/api/batch")
def start_batch():
    if batch["state"] in ("running", "stopping"):
        abort(409, description="a batch is already running - stop it first or wait for it")
    body = request.get_json(silent=True) or {}
    fmt = body.get("format", "long")
    if fmt not in ("long", "short"):
        abort(400, description="format must be 'long' or 'short'")
    queue = load_queue()
    if body.get("ids"):
        known = {s["id"] for s in queue}
        missing = [i for i in body["ids"] if i not in known]
        if missing:
            abort(404, description=f"unknown script id(s): {', '.join(missing)}")
        ids = list(dict.fromkeys(body["ids"]))
    else:   # everything of this format that has no video yet and isn't published
        ids = [s["id"] for s in queue if ("long" if is_long(s) else "short") == fmt
               and s.get("status") != "published" and not _video_path(s["id"]).exists()]
    if not ids:
        abort(400, description=f"nothing to render - every {fmt} script already has a video")
    _start_batch(fmt, ids)
    return jsonify(batch), 202


@app.get("/api/batch")
def batch_status():
    return jsonify(batch)


@app.post("/api/batch/stop")
def stop_batch():
    if batch["state"] != "running":
        abort(409, description="no batch is running")
    batch.update(stop=True, state="stopping")
    _save_batch()
    return jsonify(batch)


@app.post("/api/batch/retry")
def retry_batch():
    if batch["state"] in ("running", "stopping"):
        abort(409, description="a batch is already running")
    ids = [i["id"] for i in batch["items"] if i["state"] in ("failed", "interrupted", "waiting")]
    if not ids:
        abort(400, description="nothing to retry")
    _start_batch(batch["format"] or "long", ids)
    return jsonify(batch), 202


@app.get("/api/render")
def render_status():
    return jsonify({**job, "stages": [name for name, _ in STAGES]})


@app.get("/api/scripts/<script_id>/video")
def video(script_id):
    path = _video_path(script_id)
    if not path.exists():
        abort(404, description="not rendered yet")
    return send_file(path, mimetype="video/mp4", conditional=True)


@app.get("/api/scripts/<script_id>/metadata")
def get_metadata(script_id):
    meta = metadata.build(_script_or_404(script_id))
    return jsonify({**meta, "checklist": metadata.CHECKLIST})


@app.post("/api/scripts/<script_id>/published")
def mark_published(script_id):
    _script_or_404(script_id)
    set_status(script_id, "published")
    return jsonify(id=script_id, status="published")


# Serve the built React app (after `npm run build` in dashboard/web).
@app.get("/")
@app.get("/<path:path>")
def frontend(path="index.html"):
    if not WEB_DIST.exists():
        return "React app not built yet. Dev: cd dashboard/web && npm run dev  ->  http://localhost:5173", 200
    target = WEB_DIST / path
    return send_from_directory(WEB_DIST, path if target.is_file() else "index.html")


_load_batch()

if __name__ == "__main__":
    # threaded=True so progress polling keeps working while a render runs
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
