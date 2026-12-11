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
"""

import importlib
import multiprocessing as mp
import os
import signal
import sys
import time
import traceback
from datetime import datetime
from multiprocessing.connection import wait as wait_connections
from pathlib import Path

from tqdm import tqdm

from checkpoint import FAILED, MAX_ATTEMPTS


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
        self.requested = True
        tqdm.write(
            "\nStopping after the units now running finish. Press Ctrl+C again to stop at "
            "once. Either way, run the same command again to continue."
        )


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

    def log(self, text):
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"{stamp} {text}\n")

    def begin_stage(self, index, n_stages, name, label, total, done, failed, unit, weight=1):
        self.stage_name = name
        self.failed = failed
        self.weight = weight
        self.done, self.total = done, total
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

    def inner_update(self, slot, label, i, total):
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
    signal.signal(signal.SIGINT, signal.SIG_IGN)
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
        self.started = None
        message = self.conn.recv()  # wait until its models are loaded
        if message[0] == "init_error":
            self.process.join(5)
            raise RuntimeError(f"A worker failed to start:\n{message[1]}")

    def send(self, key, task):
        self.key = key
        self.started = time.time()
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
              timeout=None, init_path=None, init_args=(), threads=1, on_result=None):
    """Runs every unit of ``tasks`` (key -> task) not yet done, in key order.

    ``fn(task, state, report)`` returns ``{"ok": bool, "outputs": [...], "info": {...},
    "message": str}``. Outputs are paths relative to the run folder; the unit is marked
    done only after the function has written them atomically.

    Failed units are retried once at the end of the stage, then left as failed and
    reported. Returns the number of units still failed.
    """
    stop = stop or StopFlag()
    ledger.add(stage, list(tasks))
    for attempt in range(MAX_ATTEMPTS):
        todo = [key for key in ledger.todo(stage) if key in tasks]
        if not todo:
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
                        init_args, threads, on_result)
        else:
            _run_pool(stage, todo, tasks, fn_path, ledger, progress, stop, workers, timeout,
                      init_path, init_args, threads, on_result)
        if stop.requested:
            raise StopRequested(stage)
    return len([k for k in ledger.keys(stage, FAILED) if k in tasks])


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
                threads, on_result):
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
        if stop.requested:
            break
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
        _record(stage, key, result, ledger, progress, on_result)


def _run_pool(stage, todo, tasks, fn_path, ledger, progress, stop, workers, timeout,
              init_path, init_args, threads, on_result):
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
    try:
        while True:
            for worker in pool:
                if worker.key is None and queue and not stop.requested:
                    key = queue.pop()
                    ledger.start(stage, key)
                    worker.send(key, tasks[key])
            busy = [w for w in pool if w.key is not None]
            if not busy:
                break
            ready = wait_connections([w.conn for w in busy], timeout=0.5)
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
                    _record(stage, key, result, ledger, progress, on_result)
                    continue
                # The worker died (crash, out of memory): fail its unit and replace it.
                key = worker.key
                _record(stage, key, {"ok": False, "message": "worker process died",
                                     "info": {"status": "error"}}, ledger, progress, on_result)
                pool[pool.index(worker)] = _replace(ctx, worker, fn_path, init_path,
                                                    init_args, threads)
            if timeout:
                now = time.time()
                for worker in [w for w in pool if w.key is not None]:
                    if now - worker.started > timeout:
                        key = worker.key
                        _record(stage, key, {"ok": False, "message": "timeout",
                                             "info": {"status": "timeout"},
                                             "seconds": now - worker.started},
                                ledger, progress, on_result)
                        pool[pool.index(worker)] = _replace(ctx, worker, fn_path, init_path,
                                                            init_args, threads)
    except KeyboardInterrupt:
        for worker in pool:
            if worker.key is not None:
                ledger.release(stage, worker.key)
            worker.stop(graceful=False)
        pool = []
        raise
    finally:
        for worker in pool:
            worker.stop(graceful=True)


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
