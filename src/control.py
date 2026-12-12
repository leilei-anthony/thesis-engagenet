"""Pausing and stopping a run from outside it, through ``run_dir/control.json``.

The file holds one of four states, written by the monitor (``scripts/monitor.py``) or by
``run_pipeline.py --control <state>`` from a second terminal:

    run      units start as usual
    pause    no new unit starts, running units finish, workers stay loaded
    freeze   as pause, and the worker processes are suspended at once (Pause now)
    stop     as one Ctrl+C: running units finish, then the run exits and can be continued

Every start of the pipeline resets the file to ``run``. Pausing never touches the ledger,
and time spent paused or frozen doesn't count toward a unit's timeout, so a paused run
gives the same results as one that never paused.
"""

import json
import os
import time
from pathlib import Path

CONTROL_FILE = "control.json"
STATES = ("run", "pause", "freeze", "stop")
HOLD = ("pause", "freeze")


def write_control(run_dir, state, source):
    """Writes the requested state atomically (a reader sees the old file or the new one)."""
    if state not in STATES:
        raise ValueError(f"unknown state {state!r}; expected one of {', '.join(STATES)}")
    path = Path(run_dir) / CONTROL_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps({"state": state, "time": time.time(), "source": source}) + "\n",
                   encoding="utf-8")
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:      # Windows: a reader has the file open for a moment
            time.sleep(0.05 * (attempt + 1))
    tmp.unlink(missing_ok=True)
    raise PermissionError(f"could not replace {path}")


def read_control(run_dir):
    try:
        data = json.loads((Path(run_dir) / CONTROL_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "run"
    state = data.get("state")
    return state if state in STATES else "run"


class Control:
    """The state requested in ``control.json``, read at most four times a second."""

    def __init__(self, run_dir):
        self.run_dir = Path(run_dir)
        self._state = "run"
        self._checked = float("-inf")

    def reset(self):
        write_control(self.run_dir, "run", "start")
        self._state, self._checked = "run", time.monotonic()

    def state(self):
        now = time.monotonic()
        if now - self._checked >= 0.25:
            self._checked = now
            self._state = read_control(self.run_dir)
        return self._state

    def holding(self):
        return self.state() in HOLD


def suspend(pids):
    """Suspends processes and their children (Pause now). Returns those suspended."""
    import psutil

    done = []
    for pid in pids:
        try:
            process = psutil.Process(pid)
            for p in [process, *process.children(recursive=True)]:
                p.suspend()
                done.append(p.pid)
        except psutil.Error:
            pass
    return done


def resume(pids):
    import psutil

    for pid in pids:
        try:
            psutil.Process(pid).resume()
        except psutil.Error:
            pass
