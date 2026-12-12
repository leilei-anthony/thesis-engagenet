"""Stop-and-continue machinery shared by every stage of the pipeline.

Three pieces make a run safe to interrupt at any moment (Ctrl+C, shutdown, power cut):

* ``Ledger``: a SQLite table with one row per unit of work (one clip, one selector,
  one training run, ...). A unit is ``pending``, ``running``, ``done`` or ``failed``.
  SQLite commits are durable, so the ledger survives a power cut.
* Atomic writes: every output is written to a temporary file in the same folder,
  flushed to disk, then renamed into place. A file therefore exists complete or not
  at all, and a unit is marked done only after its file is in place.
* ``Manifest``: the config, library versions and data fingerprint recorded when the
  run starts, and the commit of every session. A resume refuses to continue if the
  config, libraries or data changed. The code is locked per stage (``codelock.py``), so
  that a fix to a later stage doesn't force earlier stages to be redone.
"""

import hashlib
import io
import json
import os
import platform
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

TMP_MARK = ".tmp-"

# Paths that must have no uncommitted edits when a real run starts or continues, so every
# result traces to a commit (the config file in use is added to these). Edits elsewhere
# (the manuscript, notes, other configs) don't matter.
CODE_PATHS = ("src", "scripts", "environment.yml")


# --------------------------------------------------------------------------------------
# Atomic writes
# --------------------------------------------------------------------------------------

def _tmp_path(path):
    path = Path(path)
    return path.with_name(f"{path.name}{TMP_MARK}{os.getpid()}")


def _fsync_dir(directory):
    # Makes the rename itself durable on POSIX. Windows has no directory fsync.
    if os.name == "nt":
        return
    fd = os.open(str(directory), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_path(path)
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    _fsync_dir(path.parent)


def atomic_write_text(path, text):
    atomic_write_bytes(path, text.encode("utf-8"))


def atomic_write_json(path, obj):
    atomic_write_text(path, json.dumps(obj, indent=1, sort_keys=True, default=_json_default) + "\n")


def atomic_save_npz(path, **arrays):
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    atomic_write_bytes(path, buffer.getvalue())


def atomic_write_csv(path, frame):
    atomic_write_text(path, frame.to_csv(index=False, lineterminator="\n"))


def atomic_save_torch(path, obj):
    import torch

    buffer = io.BytesIO()
    torch.save(obj, buffer)
    atomic_write_bytes(path, buffer.getvalue())


class AtomicNpyWriter:
    """Writes a large .npy file block by block, in row order, to a temporary file, then
    renames it into place. Only one block is in memory at a time.

        with AtomicNpyWriter(path, (n_rows, n_cols), dtype) as out:
            for block in blocks:          # in row order
                out.append(block)

    The file is written through an ordinary file handle, never a memory map: Windows
    can't rename a file while a memory map of it is open, and a caller could keep one
    alive by accident. A writer that ends with fewer or more rows than ``shape`` says
    raises, and leaves nothing behind.
    """

    def __init__(self, path, shape, dtype):
        self.path = Path(path)
        self.shape, self.dtype = tuple(int(s) for s in shape), np.dtype(dtype)
        self.tmp = _tmp_path(self.path)
        self.rows = 0
        self._file = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self.tmp, "wb")
        header = {"descr": np.lib.format.dtype_to_descr(self.dtype), "fortran_order": False,
                  "shape": self.shape}
        np.lib.format.write_array_header_2_0(self._file, header)
        return self

    def append(self, block):
        block = np.ascontiguousarray(block, dtype=self.dtype)
        if block.ndim == 0 or block.shape[1:] != self.shape[1:]:
            raise ValueError(f"{self.path.name}: block of shape {block.shape}, rows must be {self.shape[1:]}")
        if self.rows + len(block) > self.shape[0]:
            raise ValueError(f"{self.path.name}: more than {self.shape[0]} rows")
        self._file.write(block.tobytes())
        self.rows += len(block)

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None and self.rows != self.shape[0]:
                raise ValueError(f"{self.path.name}: {self.rows} rows written, {self.shape[0]} expected")
            if exc_type is None:
                self._file.flush()
                os.fsync(self._file.fileno())
        except BaseException:
            self._file.close()
            self.tmp.unlink(missing_ok=True)
            raise
        self._file.close()
        if exc_type is not None:
            self.tmp.unlink(missing_ok=True)
            return False
        os.replace(self.tmp, self.path)
        _fsync_dir(self.path.parent)
        return False


def _json_default(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Not JSON serializable: {type(value).__name__}")


def remove_temp_files(root):
    """Deletes temporary files left by a write that was interrupted. Returns how many."""
    root = Path(root)
    if not root.exists():
        return 0
    removed = 0
    for path in root.rglob(f"*{TMP_MARK}*"):
        if path.is_file():
            path.unlink()
            removed += 1
    return removed


# --------------------------------------------------------------------------------------
# Ledger
# --------------------------------------------------------------------------------------

PENDING, RUNNING, DONE, FAILED = "pending", "running", "done", "failed"
MAX_ATTEMPTS = 2  # a failed unit is retried once, on the next resume, then reported


class Ledger:
    """One row per unit of work. Only the main process writes to it."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), timeout=60, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS units (
                   stage TEXT NOT NULL,
                   key TEXT NOT NULL,
                   status TEXT NOT NULL,
                   attempts INTEGER NOT NULL DEFAULT 0,
                   started REAL,
                   finished REAL,
                   seconds REAL,
                   outputs TEXT,
                   info TEXT,
                   message TEXT,
                   PRIMARY KEY (stage, key))"""
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )

    def close(self):
        self.db.close()

    # -- meta -------------------------------------------------------------------------

    def get_meta(self, name, default=None):
        row = self.db.execute("SELECT value FROM meta WHERE name = ?", (name,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_meta(self, name, value):
        self.db.execute(
            "INSERT INTO meta (name, value) VALUES (?, ?) "
            "ON CONFLICT(name) DO UPDATE SET value = excluded.value",
            (name, json.dumps(value, default=_json_default)),
        )

    # -- units ------------------------------------------------------------------------

    def add(self, stage, keys):
        """Registers units as pending. Units already in the ledger keep their status."""
        with self.db:
            self.db.executemany(
                "INSERT OR IGNORE INTO units (stage, key, status) VALUES (?, ?, ?)",
                [(stage, key, PENDING) for key in keys],
            )

    def reset_interrupted(self):
        """Units left as running by a run that stopped are pending again.

        The stop wasn't the unit's fault, so the attempt it started is given back: an
        interrupted unit keeps its retry.
        """
        cursor = self.db.execute(
            "UPDATE units SET status = ?, started = NULL, attempts = MAX(attempts - 1, 0) "
            "WHERE status = ?",
            (PENDING, RUNNING),
        )
        return cursor.rowcount

    def verify_outputs(self, root):
        """Units marked done whose output files are missing are pending again."""
        root = Path(root)
        reset = 0
        rows = self.db.execute(
            "SELECT stage, key, outputs FROM units WHERE status = ? AND outputs IS NOT NULL",
            (DONE,),
        ).fetchall()
        for stage, key, outputs in rows:
            for rel in json.loads(outputs):
                if not (root / rel).is_file():
                    self.db.execute(
                        "UPDATE units SET status = ? WHERE stage = ? AND key = ?",
                        (PENDING, stage, key),
                    )
                    reset += 1
                    break
        return reset

    def start(self, stage, key):
        self.db.execute(
            "UPDATE units SET status = ?, started = ?, attempts = attempts + 1 "
            "WHERE stage = ? AND key = ?",
            (RUNNING, time.time(), stage, key),
        )

    def finish(self, stage, key, outputs=(), info=None, seconds=None):
        self.db.execute(
            "UPDATE units SET status = ?, finished = ?, seconds = ?, outputs = ?, info = ?, "
            "message = NULL WHERE stage = ? AND key = ?",
            (DONE, time.time(), seconds, json.dumps([str(p) for p in outputs]),
             json.dumps(info, default=_json_default) if info is not None else None, stage, key),
        )

    def fail(self, stage, key, message, info=None, seconds=None):
        self.db.execute(
            "UPDATE units SET status = ?, finished = ?, seconds = ?, message = ?, info = ? "
            "WHERE stage = ? AND key = ?",
            (FAILED, time.time(), seconds, message[-2000:],
             json.dumps(info, default=_json_default) if info is not None else None, stage, key),
        )

    def reset_failed(self, stage):
        """Failed units are pending again, with both attempts given back. Returns how many."""
        cursor = self.db.execute(
            "UPDATE units SET status = ?, attempts = 0, started = NULL, message = NULL "
            "WHERE stage = ? AND status = ?",
            (PENDING, stage, FAILED),
        )
        return cursor.rowcount

    def delete_stage(self, stage):
        """Forgets every unit of a stage, so it runs again from the start. Returns how many."""
        cursor = self.db.execute("DELETE FROM units WHERE stage = ?", (stage,))
        return cursor.rowcount

    def release(self, stage, key):
        """A unit abandoned by a graceful stop goes back to pending without using an attempt."""
        self.db.execute(
            "UPDATE units SET status = ?, started = NULL, attempts = MAX(attempts - 1, 0) "
            "WHERE stage = ? AND key = ?",
            (PENDING, stage, key),
        )

    def todo(self, stage):
        """Keys still to run: pending units, and failed units with an attempt left."""
        rows = self.db.execute(
            "SELECT key FROM units WHERE stage = ? AND (status = ? OR (status = ? AND attempts < ?)) "
            "ORDER BY key",
            (stage, PENDING, FAILED, MAX_ATTEMPTS),
        ).fetchall()
        return [row[0] for row in rows]

    def counts(self, stage):
        rows = self.db.execute(
            "SELECT status, COUNT(*) FROM units WHERE stage = ? GROUP BY status", (stage,)
        ).fetchall()
        counts = {PENDING: 0, RUNNING: 0, DONE: 0, FAILED: 0}
        counts.update(dict(rows))
        counts["total"] = sum(counts[s] for s in (PENDING, RUNNING, DONE, FAILED))
        return counts

    def keys(self, stage, status=None):
        if status is None:
            rows = self.db.execute("SELECT key FROM units WHERE stage = ? ORDER BY key", (stage,))
        else:
            rows = self.db.execute(
                "SELECT key FROM units WHERE stage = ? AND status = ? ORDER BY key", (stage, status)
            )
        return [row[0] for row in rows.fetchall()]

    def info(self, stage, key):
        row = self.db.execute(
            "SELECT info FROM units WHERE stage = ? AND key = ?", (stage, key)
        ).fetchone()
        return json.loads(row[0]) if row and row[0] else None

    def infos(self, stage):
        rows = self.db.execute(
            "SELECT key, status, info, message, seconds FROM units WHERE stage = ? ORDER BY key",
            (stage,),
        ).fetchall()
        return [
            {"key": key, "status": status, "info": json.loads(info) if info else None,
             "message": message, "seconds": seconds}
            for key, status, info, message, seconds in rows
        ]

    def failures(self, stage):
        rows = self.db.execute(
            "SELECT key, attempts, message FROM units WHERE stage = ? AND status = ? ORDER BY key",
            (stage, FAILED),
        ).fetchall()
        return [{"key": k, "attempts": a, "message": m} for k, a, m in rows]

    def seconds_per_unit(self, stage):
        """Wall-clock time between finished units, for the time-left estimate."""
        rows = self.db.execute(
            "SELECT finished FROM units WHERE stage = ? AND status = ? AND finished IS NOT NULL "
            "ORDER BY finished",
            (stage, DONE),
        ).fetchall()
        times = np.array([r[0] for r in rows])
        if len(times) < 2:
            return None
        gaps = np.diff(times)
        gaps = gaps[gaps < 3600]  # ignore pauses between sessions
        return float(gaps.mean()) if len(gaps) else None


# --------------------------------------------------------------------------------------
# Manifest
# --------------------------------------------------------------------------------------

class ManifestMismatch(RuntimeError):
    pass


def _git(repo_root, *args):
    result = subprocess.run(
        ["git", *args], cwd=str(repo_root), capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else None


def code_state(repo_root, config_path=None):
    """The commit, and whether the code or the config in use has uncommitted edits."""
    paths = list(CODE_PATHS)
    if config_path is not None:
        paths.append(str(Path(config_path).resolve()))
    dirty = _git(repo_root, "status", "--porcelain", "--", *paths)
    return {
        "commit": _git(repo_root, "rev-parse", "HEAD"),
        "dirty": bool(dirty),
        "dirty_files": dirty.splitlines() if dirty else [],
    }


# Packages whose version is recorded, by distribution name. Read from the installed
# package metadata, so nothing is imported (importing torch, OpenCV and MediaPipe would add
# seconds to every start). The three OpenCV packages share the cv2 module; each one
# installed is recorded.
RECORDED_PACKAGES = ("numpy", "scipy", "pandas", "scikit-learn", "imbalanced-learn", "torch",
                     "torchvision", "threadpoolctl", "opencv-python", "opencv-contrib-python",
                     "opencv-python-headless", "mediapipe", "emotiefflib")


def library_versions():
    from importlib import metadata

    versions = {"python": sys.version.split()[0], "platform": platform.platform()}
    for name in RECORDED_PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def file_sha256(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


# Settings that change only where the run lives and how many processes it uses, never its
# results: changing them doesn't stop a run from continuing. (threads_per_worker stays in the
# hash, since the number of BLAS threads can change the last digits of a sum.)
RESULT_NEUTRAL_KEYS = ("run_dir", "workers", "train_workers")


def config_sha256(config):
    kept = {k: v for k, v in config.items() if k not in RESULT_NEUTRAL_KEYS}
    text = json.dumps(kept, sort_keys=True, default=_json_default)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_manifest(config, repo_root, data_fingerprint, config_path=None):
    return {
        "code": code_state(repo_root, config_path),
        "config_sha256": config_sha256(config),
        "ethics_approval": config.get("ethics_approval"),
        "libraries": library_versions(),
        "data": data_fingerprint,
    }


def compare_manifests(old, new):
    """Lists what differs between the manifest of the run and the current state. The
    code is compared per stage, by ``codelock``."""
    differences = []
    if new["code"]["dirty"]:
        differences.append(
            "uncommitted edits in: " + ", ".join(f.strip() for f in new["code"]["dirty_files"][:10])
        )
    if old["config_sha256"] != new["config_sha256"]:
        differences.append("the config changed")
    for name, version in old["libraries"].items():
        if new["libraries"].get(name) != version:
            differences.append(f"{name} changed: {version} -> {new['libraries'].get(name)}")
    if old["data"] != new["data"]:
        changed = sorted(k for k in set(old["data"]) | set(new["data"])
                         if old["data"].get(k) != new["data"].get(k))
        differences.append(f"data changed: {', '.join(changed)}")
    return differences


def check_or_record_manifest(ledger, manifest, allow_dirty=False):
    """First start: records the manifest. Resume: refuses if anything changed."""
    if manifest["code"]["dirty"] and not allow_dirty:
        raise ManifestMismatch(
            "The code has uncommitted edits. Commit them first, so the run can be traced "
            "to one commit:\n  " + "\n  ".join(manifest["code"]["dirty_files"][:20])
        )
    old = ledger.get_meta("manifest")
    if old is None:
        ledger.set_meta("manifest", manifest)
        ledger.set_meta("started", time.time())
        record_session(ledger, manifest)
        return False
    new = dict(manifest)
    if allow_dirty:
        new = json.loads(json.dumps(manifest))
        new["code"]["dirty"] = False
    differences = compare_manifests(old, new)
    if differences:
        raise ManifestMismatch(
            "This run was started with a different config, libraries or data, so it "
            "can't be continued:\n  - " + "\n  - ".join(differences)
            + "\nRestore the original state, or start a new run in a new run_dir."
        )
    record_session(ledger, manifest)
    return True


def record_session(ledger, manifest):
    """Appends this session's start time and commit, so every result can be traced to
    the code that produced it."""
    sessions = ledger.get_meta("sessions", [])
    sessions.append({"started": time.time(), "commit": manifest["code"]["commit"],
                     "dirty": manifest["code"]["dirty"]})
    ledger.set_meta("sessions", sessions)
