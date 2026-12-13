"""The run folder's lock (src/runlock.py): one run at a time, and no stale lock after a
crash or a hard kill.

The other process in each test is a plain Python process that takes the same lock, so
these tests need nothing but the standard library and run in a second or two.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from runlock import LOCK_FILE, RunLock, RunLocked  # noqa: E402


def other_process(run_dir, body):
    """Starts a Python process that imports runlock and runs ``body``."""
    code = f"import sys; sys.path.insert(0, {str(SRC)!r})\nfrom runlock import RunLock, RunLocked\n{body}"
    return subprocess.Popen([sys.executable, "-c", code, str(run_dir)], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)


TRY_ONCE = """
try:
    RunLock(sys.argv[1]).acquire(wait=0)
except RunLocked as error:
    print(error)
    sys.exit(2)
print("got it")
"""


def test_a_second_process_is_refused_while_the_lock_is_held(tmp_path):
    with RunLock(tmp_path) as lock:
        assert lock.holder()["pid"] == os.getpid()
        out, err = other_process(tmp_path, TRY_ONCE).communicate(timeout=60)
        assert "another run is already going" in out
        assert f"process {os.getpid()}" in out
        assert "--control stop" in out
    # Released: the other process gets it now.
    proc = other_process(tmp_path, TRY_ONCE)
    out, err = proc.communicate(timeout=60)
    assert proc.returncode == 0 and "got it" in out, err


def test_a_killed_holder_leaves_no_stale_lock(tmp_path):
    holder = other_process(tmp_path, """
lock = RunLock(sys.argv[1]).acquire()      # kept: a dropped lock object closes its file
print("held", flush=True)
import time
time.sleep(600)
""")
    try:
        assert holder.stdout.readline().strip() == "held"
        with pytest.raises(RunLocked):
            RunLock(tmp_path).acquire(wait=0)
    finally:
        holder.kill()          # no clean exit: like a crash or a power cut
        holder.wait()
    # The operating system dropped the lock with the process. acquire waits a few seconds
    # for that, since Windows can be slow to release it.
    with RunLock(tmp_path) as lock:
        assert lock.holder()["pid"] == os.getpid()
    assert (tmp_path / LOCK_FILE).read_text() == ""


def test_the_lock_is_taken_once_per_holder_and_again_after_release(tmp_path):
    lock = RunLock(tmp_path).acquire()
    try:
        # A second holder in the same process is refused too: one run, one lock.
        start = time.monotonic()
        with pytest.raises(RunLocked):
            RunLock(tmp_path).acquire(wait=0.5)
        assert time.monotonic() - start >= 0.5
    finally:
        lock.release()
    lock.release()                      # releasing twice does nothing
    with RunLock(tmp_path):
        pass
    assert RunLock(tmp_path).holder() == {}
