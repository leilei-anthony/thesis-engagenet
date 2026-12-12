"""Runs the units of one stage, records each in the ledger, and shows progress.

* Work runs in persistent worker processes (``spawn``, so the same code runs on macOS
  and Windows), each with its own pipe. A worker loads its models once, then takes
  one unit at a time. A unit that runs longer than the timeout is killed and its
  worker replaced. With ``workers=0`` everything runs in the main process.
* Only the main process writes to the ledger and draws the progress bars, so parallel
  workers can't garble the output. A worker reports progress inside a long unit
  (epochs) through its pipe, and the main process shows it as a temporary bar.
* The first Ctrl+C (or SIGTERM) stops new units from starting and lets running units
  finish. A second Ctrl+C stops at once. Either way, running the same command again
  continues where the run stopped.
* ``control.json`` (``control.py``) can pause the run (no new unit starts), freeze it
  (the workers are suspended too) or stop it, from the monitor or a second terminal.
* A unit's timeout counts only time it could run: time paused or frozen, and gaps of
  more than SLEEP_GAP seconds in the main loop (the computer slept), are left out.
"""

import importlib
import multiprocessing as mp
import os
import signal
import sys
import threading
import time
import traceback
from datetime import datetime
from multiprocessing.connection import wait as wait_connections
from pathlib import Path

from tqdm import tqdm

from checkpoint import FAILED, MAX_ATTEMPTS
from control import HOLD, resume, suspend

# A main-loop tick normally takes at most half a second. A longer gap means the computer
# slept or hibernated, and that time doesn't count toward any unit's timeout.
SLEEP_GAP = 30.0


class StopRequested(Exception):
    """Raised when the user asked to stop and the current stage was left unfinished."""


# --------------------------------------------------------------------------------------
# Stop flag
# --------------------------------------------------------------------------------------

class StopFlag:
    """First Ctrl+C or SIGTERM: stop after the running units. Second Ctrl+C: stop now."""

    def __init__(self):
        self.requested = False
        self._previous = {}

    def install(self):
        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            sig = getattr(signal, name, None)
            if sig is None:
                continue
            try:
                self._previous[sig] = signal.signal(sig, self._handle)
            except (ValueError, OSError):  # not the main thread, or not supported here
                pass
        return self

    def uninstall(self):
        for sig, handler in self._previous.items():
            signal.signal(sig, handler)
        self._previous = {}

    def _handle(self, signum, frame):  # noqa: ARG002
        if self.requested:
            raise KeyboardInterrupt
        self.request()

    def request(self, source="Ctrl+C"):
        if self.requested:
            return
        self.requested = True
        again = " Press Ctrl+C to stop at once." if source == "Ctrl+C" else ""
        tqdm.write(f"\nStop requested ({source}): stopping after the units now running finish."
                   f"{again} Run the same command again to continue.")


# --------------------------------------------------------------------------------------
# Progress
# --------------------------------------------------------------------------------------

class Progress:
    """An overall bar for the stages, a bar for the current stage, and temporary bars
    for long units. Also appends to progress.log so progress can be read elsewhere."""

    def __init__(self, log_path, n_stages, enabled=True):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.enabled = enabled
        self.overall = tqdm(total=n_stages, position=0, desc="Stages", unit="stage",
                            disable=not enabled, dynamic_ncols=True)
        self.stage_bar = None
        self.inner = {}
        self.stage_name = None
        self.failed = 0
        self.weight = 1          # bar steps per unit (a training unit holds 3 runs)
        self.done = 0
        self.total = 0
        self._last_log = 0.0
        # For live.json (live.py): what each worker is doing, and the run's state.
        self.lock = threading.Lock()
        self.state = "running"
        self.stage_label = None
        self.unit_name = None
        self.n_stages = n_stages
        self.stage_index = 0
        self.workers = {}            # slot -> {"unit", "since", "pid", "inner"}
        self._rate_start = None      # (monotonic time, done) when this session's stage began
        self.paused_seconds = 0.0    # time held in this stage, left out of the rate

    def log(self, text):
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"{stamp} {text}\n")

    def begin_stage(self, index, n_stages, name, label, total, done, failed, unit, weight=1):
        with self.lock:
            self.stage_name = name
            self.stage_label, self.unit_name, self.stage_index = label, unit, index
            self.failed = failed
            self.weight = weight
            self.done, self.total = done, total
            self.workers = {}
            self._rate_start = (time.monotonic(), done)
            self.paused_seconds = 0.0
        self.overall.set_description_str(f"Stage {index}/{n_stages} {name}")
        self.overall.n = index - 1
        self.overall.refresh()
        self.stage_bar = tqdm(total=total, initial=done, position=1, desc=label, unit=unit,
                              disable=not self.enabled, dynamic_ncols=True, leave=False)
        self._postfix()
        self.log(f"{name}: start, {done}/{total} {unit} already done, {failed} failed")

    def _postfix(self):
        if self.stage_bar is not None:
            self.stage_bar.set_postfix_str(f"failed {self.failed}", refresh=True)

    def unit_finished(self, ok):
        if not ok:
            self.failed += 1
        self.done += self.weight
        if self.stage_bar is not None:
            self.stage_bar.update(self.weight)
            self._postfix()
        now = time.time()
        if now - self._last_log > 30 or self.done >= self.total:
            self._last_log = now
            self.log(f"{self.stage_name}: {self.done}/{self.total} done, {self.failed} failed")

    def worker_busy(self, slot, unit, pid):
        with self.lock:
            self.workers[slot] = {"unit": unit, "since": time.time(), "pid": pid, "inner": None}

    def worker_idle(self, slot, pid=None):
        with self.lock:
            self.workers[slot] = {"unit": None, "since": time.time(), "pid": pid, "inner": None}

    def set_state(self, state):
        with self.lock:
            self.state = state

    def add_paused(self, seconds):
        with self.lock:
            self.paused_seconds += seconds

    def snapshot(self):
        """What the stage is doing now, for live.json. Safe to call from another thread."""
        with self.lock:
            rate = left = None
            if self._rate_start is not None:
                start, done0 = self._rate_start
                elapsed = time.monotonic() - start - self.paused_seconds
                made = (self.done - done0) / max(self.weight, 1)
                if made > 0 and elapsed > 0:
                    rate = made / elapsed                     # units per second
                    left = (self.total - self.done) / max(self.weight, 1) / rate
            return {
                "state": self.state,
                "stage": self.stage_name, "stage_index": self.stage_index, "n_stages": self.n_stages,
                "label": self.stage_label, "unit": self.unit_name,
                "done": self.done // max(self.weight, 1), "total": self.total // max(self.weight, 1),
                "failed": self.failed, "rate_per_hour": rate * 3600 if rate else None,
                "seconds_left": left,
                "workers": {str(slot): {**w, "running_seconds": (time.time() - w["since"]) if w["unit"] else None}
                            for slot, w in sorted(self.workers.items())},
            }

    def inner_update(self, slot, label, i, total):
        with self.lock:
            if slot in self.workers:
                self.workers[slot]["inner"] = {"label": label, "i": i, "total": total}
        if not self.enabled:
            return
        entry = self.inner.get(slot)
        if entry is None or entry[1] != (label, total):
            if entry is not None:
                entry[0].close()
            bar = tqdm(total=total, position=2 + slot, desc=label, leave=False, dynamic_ncols=True)
            entry = (bar, (label, total))
            self.inner[slot] = entry
        entry[0].n = i
        entry[0].refresh()

    def inner_close(self, slot):
        entry = self.inner.pop(slot, None)
        if entry is not None:
            entry[0].close()

    def end_stage(self):
        with self.lock:
            self.workers = {}
            self._rate_start = None
        for slot in list(self.inner):
            self.inner_close(slot)
        if self.stage_bar is not None:
            self.log(f"{self.stage_name}: {self.done}/{self.total} done, {self.failed} failed")
            self.stage_bar.close()
            self.stage_bar = None

    def stage_complete(self, index, n_stages, name):
        self.overall.set_description_str(f"Stage {index}/{n_stages} {name} complete")
        self.overall.n = index
        self.overall.refresh()

    def close(self):
        self.end_stage()
        self.overall.close()


# --------------------------------------------------------------------------------------
# Workers
# --------------------------------------------------------------------------------------

def resolve(path):
    """'module:function' -> the function."""
    module_name, function_name = path.split(":")
    return getattr(importlib.import_module(module_name), function_name)


THREAD_VARIABLES = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")


def _set_thread_env(threads):
    for name in THREAD_VARIABLES:
        os.environ[name] = str(threads)


def _limit_threads(threads):
    """Caps the BLAS and OpenMP thread pools already loaded in this process. Without it,
    every worker starts one thread per core and the workers slow each other down."""
    try:
        from threadpoolctl import threadpool_limits

        threadpool_limits(limits=threads)
    except ImportError:
        pass


def _set_torch_threads(threads):
    if "torch" in sys.modules:
        import torch

        torch.set_num_threads(threads)


class _PipeReporter:
    def __init__(self, conn):
        self.conn = conn
        self._last = 0.0

    def __call__(self, i, total, label):
        now = time.time()
        if i in (0, total) or now - self._last > 0.5:
            self._last = now
            self.conn.send(("tick", label, i, total))


def _worker_main(conn, fn_path, init_path, init_args, threads, src_dir):
    # Ctrl+C (and, on Windows, Ctrl+Break) reaches every process of the console. Only
    # the main process decides what a stop means, so workers ignore both and finish
    # their unit; the main process stops them when it has to.
    for name in ("SIGINT", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is not None:
            signal.signal(sig, signal.SIG_IGN)
    _set_thread_env(threads)
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    try:
        fn = resolve(fn_path)
        state = resolve(init_path)(*init_args) if init_path else None
        _set_torch_threads(threads)
        _limit_threads(threads)
    except Exception:  # noqa: BLE001 - reported to the main process
        conn.send(("init_error", traceback.format_exc()))
        return
    conn.send(("ready",))
    report = _PipeReporter(conn)
    while True:
        try:
            message = conn.recv()
        except EOFError:
            return
        if message is None:
            return
        key, task = message
        start = time.perf_counter()
        try:
            result = fn(task, state, report)
        except Exception:  # noqa: BLE001 - the unit fails, the worker carries on
            result = {"ok": False, "message": traceback.format_exc()}
        result["seconds"] = time.perf_counter() - start
        conn.send(("result", key, result))


class _Worker:
    def __init__(self, ctx, slot, fn_path, init_path, init_args, threads):
        self.slot = slot
        self.conn, child = ctx.Pipe()
        src_dir = str(Path(__file__).resolve().parent)
        self.process = ctx.Process(
            target=_worker_main,
            args=(child, fn_path, init_path, init_args, threads, src_dir),
            daemon=True,
        )
        self.process.start()
        child.close()
        self.key = None
        self.started = None      # time.monotonic() when the unit started, moved on by pauses
        message = self.conn.recv()  # wait until its models are loaded
        if message[0] == "init_error":
            self.process.join(5)
            raise RuntimeError(f"A worker failed to start:\n{message[1]}")

    def send(self, key, task):
        self.key = key
        self.started = time.monotonic()
        self.conn.send((key, task))

    def stop(self, graceful=True):
        if graceful and self.process.is_alive():
            try:
                self.conn.send(None)
            except (BrokenPipeError, OSError):
                pass
            self.process.join(5)
        if self.process.is_alive():
            self.process.kill()
            self.process.join(5)
        self.conn.close()


def run_units(stage, tasks, fn_path, ledger, progress=None, stop=None, workers=0,
              timeout=None, init_path=None, init_args=(), threads=1, on_result=None, control=None):
    """Runs every unit of ``tasks`` (key -> task) not yet done, in key order.

    ``fn(task, state, report)`` returns ``{"ok": bool, "outputs": [...], "info": {...},
    "message": str}``. Outputs are paths relative to the run folder; the unit is marked
    done only after the function has written them atomically.

    Failed units are retried once at the end of the stage, then left as failed and
    reported. Returns the number of units still failed. ``control`` (a
    ``control.Control``) can hold or stop the run.
    """
    stop = stop or StopFlag()
    ledger.add(stage, list(tasks))
    for attempt in range(MAX_ATTEMPTS):
        todo = [key for key in ledger.todo(stage) if key in tasks]
        if not todo:
            break
        wait_while_held(control, stop, progress)
        if stop.requested:
            break
        if attempt > 0 and progress is not None:
            progress.log(f"{stage}: retrying {len(todo)} failed units once")
            progress.done = max(0, progress.done - len(todo) * progress.weight)
            progress.failed = max(0, progress.failed - len(todo))
            if progress.stage_bar is not None:
                progress.stage_bar.n = progress.done
                progress.stage_bar.refresh()
        if workers <= 0:
            _run_inline(stage, todo, tasks, fn_path, ledger, progress, stop, init_path,
                        init_args, threads, on_result, control)
        else:
            _run_pool(stage, todo, tasks, fn_path, ledger, progress, stop, workers, timeout,
                      init_path, init_args, threads, on_result, control)
        if stop.requested:
            break
    if stop.requested:
        raise StopRequested(stage)
    return len([k for k in ledger.keys(stage, FAILED) if k in tasks])


def _apply_stop(control, stop):
    if control is not None and control.state() == "stop":
        stop.request("stop from the monitor or --control")


def wait_while_held(control, stop, progress):
    """Waits while the run is paused or frozen, before a new unit or stage starts.
    Returns the seconds waited."""
    if control is None:
        return 0.0
    _apply_stop(control, stop)
    if stop.requested or not control.holding():
        return 0.0
    start = time.monotonic()
    if progress is not None:
        progress.log(f"paused ({control.state()})")
    while control.holding() and not stop.requested:
        if progress is not None:
            progress.set_state("paused" if control.state() == "pause" else "frozen")
        time.sleep(0.25)
        _apply_stop(control, stop)
    waited = time.monotonic() - start
    if progress is not None:
        progress.add_paused(waited)
        progress.set_state("stopping" if stop.requested else "running")
        progress.log(f"resumed after {waited:.0f} s")
    return waited


def _record(stage, key, result, ledger, progress, on_result):
    if result.get("ok"):
        ledger.finish(stage, key, outputs=result.get("outputs", ()), info=result.get("info"),
                      seconds=result.get("seconds"))
    else:
        ledger.fail(stage, key, result.get("message", "failed"), info=result.get("info"),
                    seconds=result.get("seconds"))
    if on_result is not None:
        on_result(key, result)
    if progress is not None:
        progress.unit_finished(bool(result.get("ok")))


_INLINE_STATE = {}


def _run_inline(stage, todo, tasks, fn_path, ledger, progress, stop, init_path, init_args,
                threads, on_result, control=None):
    fn = resolve(fn_path)
    cache_key = (init_path, repr(init_args))
    if init_path and cache_key not in _INLINE_STATE:
        _INLINE_STATE.clear()
        _INLINE_STATE[cache_key] = resolve(init_path)(*init_args)
    state = _INLINE_STATE.get(cache_key)

    def report(i, total, label):
        if progress is not None:
            progress.inner_update(0, label, i, total)

    for key in todo:
        # In the main process, Pause now can only act between units, like Pause.
        wait_while_held(control, stop, progress)
        if stop.requested:
            break
        if progress is not None:
            progress.worker_busy(0, key, os.getpid())
        ledger.start(stage, key)
        start = time.perf_counter()
        try:
            result = fn(tasks[key], state, report)
        except KeyboardInterrupt:
            ledger.release(stage, key)
            raise
        except Exception:  # noqa: BLE001 - the unit fails, the stage carries on
            result = {"ok": False, "message": traceback.format_exc()}
        result["seconds"] = time.perf_counter() - start
        if progress is not None:
            progress.inner_close(0)
            progress.worker_idle(0, os.getpid())
        _record(stage, key, result, ledger, progress, on_result)


def _run_pool(stage, todo, tasks, fn_path, ledger, progress, stop, workers, timeout,
              init_path, init_args, threads, on_result, control=None):
    ctx = mp.get_context("spawn")
    queue = list(todo)
    queue.reverse()  # pop() from the end keeps key order
    n_workers = min(workers, len(queue))
    # Children inherit the environment at spawn, before they import numpy.
    saved = {name: os.environ.get(name) for name in THREAD_VARIABLES}
    _set_thread_env(threads)
    try:
        pool = [_Worker(ctx, slot, fn_path, init_path, init_args, threads) for slot in range(n_workers)]
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    if progress is not None:
        for worker in pool:
            progress.worker_idle(worker.slot, worker.process.pid)
    frozen = False                    # workers suspended by Pause now
    suspended = []                    # their pids, children included
    held_since = None                 # monotonic time the hold began
    last_tick = time.monotonic()
    try:
        while True:
            # Pause, Pause now and Stop, from control.json. A stop request thaws the
            # workers, so the running units can finish.
            _apply_stop(control, stop)
            state = control.state() if control is not None else "run"
            hold = state in HOLD and not stop.requested
            if hold and state == "freeze" and not frozen:
                suspended, frozen = suspend([w.process.pid for w in pool]), True
                if progress is not None:
                    progress.log("frozen: workers suspended")
            elif frozen and not (hold and state == "freeze"):
                resume(suspended)
                suspended, frozen = [], False
                if progress is not None:
                    progress.log("workers resumed")
            if hold and held_since is None:
                held_since = time.monotonic()
                if progress is not None:
                    progress.log(f"paused ({state})")
            elif not hold and held_since is not None:
                held, held_since = time.monotonic() - held_since, None
                if progress is not None:
                    progress.add_paused(held)
                    progress.log(f"resumed after {held:.0f} s")
            if progress is not None:
                running = any(w.key is not None for w in pool)
                progress.set_state("stopping" if stop.requested else "frozen" if frozen else
                                   ("pausing" if running else "paused") if hold else "running")
            for worker in pool:
                if worker.key is None and queue and not stop.requested and not hold:
                    key = queue.pop()
                    ledger.start(stage, key)
                    worker.send(key, tasks[key])
                    if progress is not None:
                        progress.worker_busy(worker.slot, key, worker.process.pid)
            busy = [w for w in pool if w.key is not None]
            if not busy and (not queue or stop.requested):
                break
            if busy and not frozen:
                ready = wait_connections([w.conn for w in busy], timeout=0.5)
            else:
                time.sleep(0.25)
                ready = []
            # Time that doesn't count toward a timeout: frozen, or the computer asleep.
            now = time.monotonic()
            gap = now - last_tick
            last_tick = now
            if frozen or gap > SLEEP_GAP:
                for worker in busy:
                    worker.started += gap
                if gap > SLEEP_GAP and progress is not None:
                    progress.log(f"the computer seems to have slept for {gap:.0f} s; not counted "
                                 "toward timeouts")
            for worker in busy:
                if worker.conn not in ready:
                    continue
                try:
                    message = worker.conn.recv()
                except (EOFError, OSError):
                    message = ("died",)
                if message[0] == "tick":
                    if progress is not None:
                        progress.inner_update(worker.slot, message[1], message[2], message[3])
                    continue
                if message[0] == "result":
                    _, key, result = message
                    worker.key = None
                    if progress is not None:
                        progress.inner_close(worker.slot)
                        progress.worker_idle(worker.slot, worker.process.pid)
                    _record(stage, key, result, ledger, progress, on_result)
                    continue
                # The worker died (crash, out of memory): fail its unit and replace it.
                key = worker.key
                _record(stage, key, {"ok": False, "message": "worker process died",
                                     "info": {"status": "error"}}, ledger, progress, on_result)
                fresh = _replace(ctx, worker, fn_path, init_path, init_args, threads)
                pool[pool.index(worker)] = fresh
                if progress is not None:
                    progress.worker_idle(fresh.slot, fresh.process.pid)
            if timeout and not frozen:
                now = time.monotonic()
                for worker in [w for w in pool if w.key is not None]:
                    if now - worker.started > timeout:
                        key = worker.key
                        _record(stage, key, {"ok": False, "message": "timeout",
                                             "info": {"status": "timeout"},
                                             "seconds": now - worker.started},
                                ledger, progress, on_result)
                        fresh = _replace(ctx, worker, fn_path, init_path, init_args, threads)
                        pool[pool.index(worker)] = fresh
                        if progress is not None:
                            progress.inner_close(fresh.slot)
                            progress.worker_idle(fresh.slot, fresh.process.pid)
    except KeyboardInterrupt:
        resume(suspended)
        for worker in pool:
            if worker.key is not None:
                ledger.release(stage, worker.key)
            worker.stop(graceful=False)
        pool = []
        raise
    finally:
        resume(suspended)
        for worker in pool:
            worker.stop(graceful=True)
        if progress is not None:
            progress.set_state("stopping" if stop.requested else "running")


def _replace(ctx, worker, fn_path, init_path, init_args, threads):
    worker.key = None
    worker.stop(graceful=False)
    saved = {name: os.environ.get(name) for name in THREAD_VARIABLES}
    _set_thread_env(threads)
    try:
        return _Worker(ctx, worker.slot, fn_path, init_path, init_args, threads)
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
