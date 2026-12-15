"""DevShorts runner - chains every stage for one script.

  python run.py next             render the next pending script in the queue
  python run.py <id>             (re)render a specific script, whatever its status
  python run.py list             show the queue and each script's status
  python run.py published <id>   mark a script as published after you upload it

A stage that fails stops the run and leaves the status unchanged, so you can fix it and run again.
Status flow: pending -> ready (final.mp4 + metadata.txt) -> published (after your manual upload).
API upload is parked until Google's audit passes - API uploads from unaudited projects get locked private.
The dashboard (dashboard/api.py) calls run_pipeline() directly, so CLI and dashboard behave the same.
"""
import inspect
import sys
import time
from typing import Callable

from src import assemble, captions, metadata, sound, visuals, voice
from src.job_queue import get_script, job_dir, load_queue, next_pending, set_status

STAGES = [
    ("voice", voice.run),
    ("visuals", visuals.run),
    ("captions", captions.run),
    ("sound", sound.run),
    ("assemble", assemble.run),
    ("metadata", metadata.run),
]


class StageError(Exception):
    def __init__(self, stage: str, cause: Exception):
        super().__init__(f"stage '{stage}' failed: {cause!r}")
        self.stage = stage
        self.cause = cause


def run_pipeline(
    script_id: str,
    on_stage: Callable[[str], None] | None = None,
    on_progress: Callable[[float, float | None], None] | None = None,
) -> None:
    """Run every stage for one script. Raises KeyError (unknown id) or StageError.

    on_stage(name) is called before each stage starts.
    on_progress(fraction, seconds_left) is passed to stages that support it (assemble - the slow one).
    """
    get_script(script_id)  # fail fast on unknown ids
    for name, stage in STAGES:
        if on_stage:
            on_stage(name)
        try:
            if on_progress and "on_progress" in inspect.signature(stage).parameters:
                stage(script_id, on_progress=on_progress)
            else:
                stage(script_id)
        except Exception as exc:
            raise StageError(name, exc) from exc
    set_status(script_id, "ready")


def _print_progress(done: float, left: float | None) -> None:
    eta = f"~{left:.0f}s left" if left is not None else "estimating..."
    print(f"\r     encoding {done:4.0%}  {eta}      ", end="" if done < 1 else "\n", flush=True)


def render(script_id: str) -> None:
    try:
        script = get_script(script_id)
    except KeyError:
        sys.exit(f"No script '{script_id}' in the queue. Try:  python run.py list")
    print(f"\n=== {script_id}: {script['title']} ===")
    started = time.time()
    try:
        run_pipeline(script_id, on_stage=lambda name: print(f"  -> {name}"), on_progress=_print_progress)
    except StageError as err:
        print(f"\nFAILED at stage '{err.stage}': {err.cause!r}")
        print(f"fix it, then rerun:  python run.py {script_id}")
        sys.exit(1)
    out = job_dir(script_id)
    print(f"\nDone in {time.time() - started:.0f}s. Status: ready")
    print(f"  video:    {out / 'final.mp4'}")
    print(f"  metadata: {out / 'metadata.txt'}")
    print("Review it, upload in YouTube Studio, then:  python run.py published " + script_id)


def show_queue() -> None:
    for item in load_queue():
        print(f"{item.get('status', '?'):10} {item.get('series', 'concept'):9} {item['id']:28} {item['title']}")


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "published":
        get_script(sys.argv[2])
        set_status(sys.argv[2], "published")
        print(f"{sys.argv[2]} marked as published.")
        return
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    arg = sys.argv[1]
    if arg == "list":
        show_queue()
    elif arg == "next":
        script = next_pending()
        if script is None:
            sys.exit("Queue is empty - no 'pending' scripts. Add some to queue/scripts.json.")
        render(script["id"])
    else:
        render(arg)


if __name__ == "__main__":
    main()
