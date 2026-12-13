"""One run at a time in a run folder (``<run_dir>/run.lock``).

``scripts/run_pipeline.py`` takes this lock before it opens the ledger and holds it until
it exits. A second start on the same run folder while the first is still going is
refused, with the first one's process id and start time. ``--status`` and ``--control``
don't take it, so they work while a run is going.

The lock is the operating system's own lock on the file (``msvcrt.locking`` on Windows,
``fcntl.flock`` elsewhere), so it goes away when the process ends in any way, a crash, a
hard kill or a power cut included. There is never a stale lock to delete by hand.
Windows may take a moment to release the lock of a killed process, so ``acquire`` waits
up to ``WAIT_SECONDS`` before it refuses.

The file holds one line of JSON about the run that holds the lock (process id, start
time, computer), for the refusal message. On Windows other processes can't read a locked
byte range, so the lock covers one byte far past that line (``LOCK_OFFSET``), never the
line itself.
"""

import json
import os
import socket
import sys
import time
from pathlib import Path

LOCK_FILE = "run.lock"
LOCK_OFFSET = 1 << 20    # the locked byte, past the line of JSON
WAIT_SECONDS = 5.0


class RunLocked(RuntimeError):
    """Another process holds the run folder's lock."""


def _try_lock(f):
    if sys.platform == "win32":
        import msvcrt

        f.seek(LOCK_OFFSET)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(f):
    if sys.platform == "win32":
        import msvcrt

        f.seek(LOCK_OFFSET)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(f.fileno(), fcntl.LOCK_UN)


class RunLock:
    def __init__(self, run_dir):
        self.path = Path(run_dir) / LOCK_FILE
        self._file = None

    def holder(self):
        """What the lock file says about the run holding it: {} if it says nothing."""
        try:
            line = self.path.read_text(encoding="utf-8").splitlines()[0]
            return json.loads(line)
        except (OSError, ValueError, IndexError):
            return {}

    def acquire(self, wait=WAIT_SECONDS):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # a+: never truncates a file another run holds. Unbuffered, so every seek reaches
        # the file descriptor the operating system's lock reads its position from.
        f = open(self.path, "a+b", buffering=0)
        deadline = time.monotonic() + wait
        while not _try_lock(f):
            if time.monotonic() >= deadline:
                f.close()
                raise RunLocked(self._message())
            time.sleep(0.2)
        f.seek(0)
        f.truncate()
        info = {"pid": os.getpid(), "started": time.time(), "host": socket.gethostname()}
        f.write((json.dumps(info) + "\n").encode("utf-8"))
        f.flush()
        self._file = f
        return self

    def release(self):
        if self._file is None:
            return
        try:
            self._file.seek(0)
            self._file.truncate()        # an empty file: no run holds it
            self._file.flush()
            _unlock(self._file)
        except OSError:
            pass                         # closing the file releases the lock anyway
        finally:
            self._file.close()
            self._file = None

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()

    def _message(self):
        who = self.holder()
        text = "another run is already going in this run folder"
        if who.get("pid"):
            started = time.strftime("%Y-%m-%d %H:%M", time.localtime(who.get("started", 0)))
            text += f" (process {who['pid']} on {who.get('host', 'this computer')}, started {started})"
        return (text + ". Stop it first, with the monitor's Stop button or --control stop, "
                "or wait for it to end.")
