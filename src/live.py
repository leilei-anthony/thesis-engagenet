"""``run_dir/live.json``: what the run is doing now, rewritten every second by a thread of
the main process, for the monitor (``scripts/monitor.py``).

It holds the run's state (running, pausing, paused, frozen, stopping, or how it ended),
the current stage with its counts, rate and time left, what each worker is doing, the
CPU and memory in use, and a heartbeat. A heartbeat older than a few seconds means the
run is not running. Nothing reads this file to decide anything, so it can't change
results.
"""

import json
import os
import threading
import time
from pathlib import Path

LIVE_FILE = "live.json"


def _write(path, data):
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, default=str) + "\n", encoding="utf-8")
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:      # Windows: the monitor is reading it at this moment
            time.sleep(0.02 * (attempt + 1))
    tmp.unlink(missing_ok=True)


class Resources:
    """CPU and memory of the main process and its workers, and of the whole computer."""

    def __init__(self):
        try:
            import psutil
        except ImportError:
            psutil = None
        self.psutil = psutil
        self._processes = {}
        self.peak_rss_mb = {}        # name -> the most memory seen for that process

    def _process(self, pid):
        process = self._processes.get(pid)
        if process is None:
            process = self.psutil.Process(pid)
            process.cpu_percent(None)     # the first call only starts the measurement
            self._processes[pid] = process
        return process

    def measure(self, worker_pids):
        if self.psutil is None:
            return None
        psutil = self.psutil
        per_process = {}
        for name, pid in [("main", os.getpid()), *worker_pids]:
            if pid is None:
                continue
            try:
                process = self._process(pid)
                with process.oneshot():
                    per_process[name] = {"pid": pid, "cpu_percent": process.cpu_percent(None),
                                         "rss_mb": process.memory_info().rss / 2**20,
                                         "status": process.status()}
            except psutil.Error:
                self._processes.pop(pid, None)
        for name, p in per_process.items():
            self.peak_rss_mb[name] = max(self.peak_rss_mb.get(name, 0.0), p["rss_mb"])
        memory = psutil.virtual_memory()
        return {"processes": per_process, "peak_rss_mb": dict(self.peak_rss_mb),
                "cpu_percent": psutil.cpu_percent(None), "cpu_count": psutil.cpu_count(),
                "memory_used_percent": memory.percent, "memory_available_mb": memory.available / 2**20,
                "run_rss_mb": sum(p["rss_mb"] for p in per_process.values())}


class LiveWriter:
    """Writes live.json every ``interval`` seconds from a daemon thread."""

    def __init__(self, run_dir, progress, info=None, interval=1.0):
        self.path = Path(run_dir) / LIVE_FILE
        self.progress = progress
        self.info = dict(info or {})
        self.interval = interval
        self.started = time.time()
        self.resources = Resources()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="live.json", daemon=True)

    def start(self):
        self.write()
        self._thread.start()
        return self

    def _loop(self):
        while not self._stop.wait(self.interval):
            try:
                self.write()
            except Exception:  # noqa: BLE001 - the monitor must never stop the run
                pass

    def write(self, ended=None):
        snapshot = self.progress.snapshot()
        pids = [(f"worker {slot}", w.get("pid")) for slot, w in snapshot["workers"].items()
                if w.get("pid") not in (None, os.getpid())]
        if ended is not None:
            snapshot["state"] = ended
        resources = self.resources.measure(pids)
        _write(self.path, {**self.info, **snapshot, "heartbeat": time.time(), "pid": os.getpid(),
                           "session_started": self.started, "ended": ended is not None,
                           "resources": resources,
                           "peak_rss_mb": (resources or {}).get("peak_rss_mb")})

    def stop(self, ended):
        """Stops the thread and writes the final state: finished, stopped or error."""
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(5)
        try:
            self.write(ended=ended)
        except Exception:  # noqa: BLE001
            pass
