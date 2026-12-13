"""End-to-end runs of scripts/run_pipeline.py on made-up clips (no video is read).

* The whole pipeline runs from one command.
* Killed hard (the whole process tree at once, like a power cut) at random moments and
  continued each time, it ends with exactly the same results as an uninterrupted run,
  and every unit is done once.
* One Ctrl+C stops it cleanly and says how to continue.
* Paused, frozen and resumed through control.json, it gives the same results.
* A second start on the same run folder while a run is going is refused.
* --redo and --retry_failed run work again and give the same results.
* A changed config, or changed code of a started stage, makes it refuse to continue.
* It refuses to start with missing videos, or with --allow_dirty on a config that is not
  a test config.

The DAiSEE half uses ids made only of digits, as DAiSEE's are, so the pipeline must keep
ids as text when it reads its own files back.

These tests take a few minutes: run them with ``pytest -m slow``. They run on Windows
and on macOS or Linux.
"""

import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "run_pipeline.py"
WINDOWS = os.name == "nt"

pytestmark = [pytest.mark.slow]

SMALL = {
    "backend": "synthetic",
    "test_run": True,
    "workers": 2,
    "train_workers": 2,
    "threads_per_worker": 1,
    "clip_timeout_seconds": 120,
    "synthetic": {"frames": 300, "short_clip_rate": 0.05, "no_face_rate": 0.03},
    "datasets": {
        "engagenet": {"adapter": "synthetic", "participants": {"train": 6, "validation": 3, "test": 4},
                      "clips_per_participant": 5, "missing_video_rate": 0.03},
        "daisee": {"adapter": "synthetic", "participants": {"train": 6, "validation": 3, "test": 4},
                   "clips_per_participant": 5, "id_style": "daisee"},
    },
    # A smaller training grid keeps the test short; the full grid is checked by --dry_run.
    "study": {"conditions": ["sme3", "pos3", "rand3", "cp3", "bocpd3", "learned3"],
              "combinations": ["mean", "mean_selfsim"], "versions": [1, 2, 3, 4, 5]},
    "analysis": {"allow_incomplete": True},
}


def write_config(tmp_path, name, **overrides):
    config = json.loads(json.dumps(SMALL))
    config.update(overrides)
    config["run_dir"] = str(tmp_path / name)
    path = tmp_path / f"{name}.yaml"
    path.write_text(yaml.safe_dump(config))
    return path


def run(config, *extra, timeout=1800):
    return subprocess.run([sys.executable, str(SCRIPT), "--config", str(config), "--allow_dirty",
                           "--allow_missing_videos", "--no_progress", *extra], capture_output=True, text=True, timeout=timeout,
                          cwd=REPO)


def start(config, *extra):
    """Starts the pipeline in its own process group, so it can be killed or interrupted
    as a whole, workers included."""
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS
             else {"start_new_session": True})
    return subprocess.Popen([sys.executable, str(SCRIPT), "--config", str(config), "--allow_dirty",
                             "--allow_missing_videos", "--no_progress", *extra], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, cwd=REPO, **group)


def hard_kill(proc):
    """Kills the pipeline and all its workers at once, like a power cut."""
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGKILL)
    proc.wait()
    time.sleep(0.5 if WINDOWS else 0)   # let Windows release the killed workers' files


def units_done(run_dir, stage):
    """Units of ``stage`` done so far, read from the ledger without locking it."""
    db = Path(run_dir) / "state.sqlite"
    if not db.exists():
        return 0
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
        try:
            return con.execute("SELECT COUNT(*) FROM units WHERE stage = ? AND status = 'done'",
                               (stage,)).fetchone()[0]
        finally:
            con.close()
    except sqlite3.OperationalError:     # the ledger is being created
        return 0


def interrupt(proc):
    """One Ctrl+C. On Windows a separate process group can only receive Ctrl+Break, which
    the pipeline treats the same way."""
    if WINDOWS:
        proc.send_signal(signal.CTRL_BREAK_EVENT)
    else:
        os.killpg(proc.pid, signal.SIGINT)


def results(run_dir):
    """Every result file, with content, except logs, the ledger, the live status, the
    pause control, the run lock and measured times."""
    run_dir = Path(run_dir)
    out = {}
    for path in sorted(run_dir.rglob("*")):
        rel = path.relative_to(run_dir).as_posix()
        if (not path.is_file() or ".tmp-" in rel
                or rel.startswith(("state.sqlite", "progress.log", "live.json", "control.json", "run.lock",
                                   "superseded/"))):
            continue
        if rel.endswith(".npz"):
            # Compared by content: zip entries carry the time they were written.
            with np.load(path) as f:
                out[rel] = {k: f[k].tobytes() for k in f.files
                            if not (rel.startswith("pass1/") and k == "seconds")}
        elif rel.endswith("clips.csv") and rel.startswith("features/"):
            import pandas as pd

            frame = pd.read_csv(path)
            out[rel] = frame.drop(columns=[c for c in frame.columns if "seconds" in c]).to_csv()
        elif rel == "study/runs.jsonl":
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            for row in rows:
                row.pop("group_seconds", None)
            out[rel] = sorted(json.dumps(r, sort_keys=True) for r in rows)
        elif rel.endswith(".pt"):
            import torch

            saved = torch.load(path, weights_only=False)
            out[rel] = {k: v.numpy().tobytes() for k, v in saved["state_dict"].items()}
        else:
            out[rel] = path.read_bytes()
    return out


@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("reference")
    config = write_config(tmp, "ref")
    done = run(config)
    assert done.returncode == 0, done.stdout + done.stderr
    return tmp / "ref"


def test_uninterrupted_run_completes(reference):
    summary = json.loads((reference / "analysis" / "engagenet" / "summary.json").read_text())
    assert summary["comparisons_planned"] == 594
    # 2 arms x 6 conditions x 3 classifiers x 2 combinations x 5 versions per dataset
    assert summary["runs_found"] == 360
    assert (reference / "analysis" / "generalization" / "generalization_selection.csv").exists()
    status = run(write_config(reference.parent, "ref"), "--status")
    assert "train: 240/240 done, 0 failed" in status.stdout


def done_units(run_dir):
    """Units the ledger records as done (read while the run writes; WAL allows it)."""
    path = Path(run_dir) / "state.sqlite"
    if not path.exists():
        return 0
    db = sqlite3.connect(str(path), timeout=30)
    try:
        return db.execute("SELECT COUNT(*) FROM units WHERE status = 'done'").fetchone()[0]
    except sqlite3.OperationalError:  # the table isn't there yet
        return 0
    finally:
        db.close()


def test_killed_repeatedly_gives_identical_results(reference, tmp_path):
    """SIGKILL at random moments until the run finishes.

    A session is killed a random 0-4 s after it has finished its first unit, so every
    session moves the run forward and kills land inside every stage. Every fourth session
    is killed at a random time instead, whether or not it has done anything, so kills also
    land during start-up, the manifest check and the changes between stages.
    """
    config = write_config(tmp_path, "killed")
    run_dir = tmp_path / "killed"
    rng = np.random.default_rng(7)
    kills = 0
    deadline = time.time() + 1800
    for session in range(150):
        assert time.time() < deadline, "the run did not finish in time"
        before = done_units(run_dir)
        proc = start(config)
        if session % 4 == 3:
            wait = float(rng.uniform(1.0, 15.0))
        else:
            limit = time.time() + 300
            while proc.poll() is None and done_units(run_dir) <= before and time.time() < limit:
                time.sleep(0.1)
            assert time.time() < limit, "a session made no progress in 5 minutes"
            wait = float(rng.uniform(0.0, 4.0))
        try:
            proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            hard_kill(proc)
            proc.stdout.close()
            kills += 1
            continue
        output = proc.stdout.read()
        proc.stdout.close()
        assert proc.returncode == 0, output
        break
    else:
        pytest.fail("the run did not finish")
    assert kills >= 3, "the test should interrupt the run several times"
    expected, got = results(reference), results(tmp_path / "killed")
    assert sorted(got) == sorted(expected)
    different = [k for k in expected if got[k] != expected[k]]
    assert not different, different[:10]
    db = sqlite3.connect(tmp_path / "killed" / "state.sqlite")
    statuses = dict(db.execute("SELECT status, COUNT(*) FROM units GROUP BY status").fetchall())
    assert set(statuses) == {"done"}, statuses
    ref_db = sqlite3.connect(reference / "state.sqlite")
    assert (db.execute("SELECT stage, key FROM units ORDER BY stage, key").fetchall()
            == ref_db.execute("SELECT stage, key FROM units ORDER BY stage, key").fetchall())


def test_ctrl_c_stops_cleanly_and_status_counts_continue(tmp_path):
    config = write_config(tmp_path, "interrupted")
    proc = start(config)
    log = tmp_path / "interrupted" / "progress.log"
    deadline = time.time() + 600
    # Wait until the train stage has finished a unit (240 units, so most remain). A fixed
    # wait after the stage starts isn't enough: on Windows the workers take longer than
    # that to load torch, and no unit would have started yet.
    while time.time() < deadline and units_done(tmp_path / "interrupted", "train") == 0:
        time.sleep(0.5)
    interrupt(proc)
    output, _ = proc.communicate(timeout=600)
    assert proc.returncode == 3, output
    assert "Run the same command again" in output
    status = run(config, "--status").stdout
    line = next(l for l in status.splitlines() if l.strip().startswith("train:"))
    done = int(line.split(":")[1].split("/")[0])
    assert 0 < done < 240 and "/240 done, 0 failed" in line
    finished = run(config)
    assert finished.returncode == 0, finished.stdout + finished.stderr
    resumed_log = log.read_text().split("stopped by the user")[-1]
    # The bar of the continued run starts from the runs already done (3 per unit).
    assert f"train: start, {done * 3}/720 runs already done" in resumed_log


def test_changed_config_refuses_to_continue(tmp_path):
    config = write_config(tmp_path, "changed")
    proc = start(config)
    time.sleep(6)
    hard_kill(proc)
    proc.stdout.close()
    changed = write_config(tmp_path, "changed", threads_per_worker=2)
    result = run(changed)
    assert result.returncode == 2
    assert "the config changed" in result.stderr
    # Moving the run folder and using fewer processes don't change results, so they don't
    # stop it from continuing.
    import shutil

    shutil.copytree(tmp_path / "changed", tmp_path / "moved")
    moved = write_config(tmp_path, "moved", workers=1, train_workers=1)
    result = run(moved, "--until", "pass1")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Continuing the run" in result.stdout


def assert_same_results(expected_dir, got_dir):
    expected, got = results(expected_dir), results(got_dir)
    assert sorted(got) == sorted(expected)
    different = [k for k in expected if got[k] != expected[k]]
    assert not different, different[:10]


def test_paused_and_frozen_run_gives_identical_results(reference, tmp_path):
    from control import write_control

    config = write_config(tmp_path, "paused")
    run_dir = tmp_path / "paused"
    proc = start(config)
    try:
        log = run_dir / "progress.log"
        deadline = time.time() + 600
        for state, wait_for in (("freeze", " pass1: start"), ("pause", " pass2: start")):
            while not (log.exists() and wait_for in log.read_text()):
                assert time.time() < deadline and proc.poll() is None, "the run did not get there"
                time.sleep(0.2)
            write_control(run_dir, state, "test")
            time.sleep(4)
            live = json.loads((run_dir / "live.json").read_text())
            assert live["state"] in (("frozen",) if state == "freeze" else ("paused", "pausing"))
            if state == "freeze":
                # A second start on the same run folder is refused while this one holds it.
                second = run(config, timeout=300)
                assert second.returncode == 2, second.stderr
                assert "another run is already going in this run folder" in second.stderr
                assert f"process {proc.pid}" in second.stderr
            write_control(run_dir, "run", "test")
        output, _ = proc.communicate(timeout=1800)
    finally:
        if proc.poll() is None:
            hard_kill(proc)
    assert proc.returncode == 0, output
    text = (run_dir / "progress.log").read_text()
    # Frozen inside a stage, or between two stages, before any worker started.
    assert "frozen: workers suspended" in text or "paused (freeze)" in text
    assert "paused (pause)" in text
    assert json.loads((run_dir / "live.json").read_text())["state"] == "finished"
    assert_same_results(reference, run_dir)


def test_redo_and_retry_failed_give_identical_results(reference, tmp_path):
    import shutil

    shutil.copytree(reference, tmp_path / "again")
    config = write_config(tmp_path, "again")
    redo = run(config, "--redo", "analyze", "--yes")
    assert redo.returncode == 0, redo.stdout + redo.stderr
    assert "analyze: all 3 units will run again" in redo.stdout
    assert (tmp_path / "again" / "superseded").exists()
    retry = run(config, "--retry_failed", "train", "--yes")
    assert retry.returncode == 0, retry.stdout + retry.stderr
    # train has no failed unit, so only the stage after it runs again.
    assert "analyze: all 3 units will run again" in retry.stdout
    assert "failed units will run again" not in retry.stdout
    assert_same_results(reference, tmp_path / "again")
    # Without --yes and without a terminal, nothing changes.
    asked = run(config, "--redo", "analyze")
    assert asked.returncode == 2 and "Add --yes" in asked.stderr


def test_changed_code_of_a_started_stage_refuses_to_continue(reference, tmp_path):
    import shutil

    shutil.copytree(reference, tmp_path / "edited")
    config = write_config(tmp_path, "edited")
    db = sqlite3.connect(tmp_path / "edited" / "state.sqlite")
    locks = json.loads(db.execute("SELECT value FROM meta WHERE name = 'code_locks'").fetchone()[0])
    assert set(locks) == {"pass1", "cues", "selectors", "select", "pass2", "assemble", "train", "analyze"}
    locks["select"]["files"]["selection.py"] = "0" * 40          # as if selection.py had changed
    db.execute("UPDATE meta SET value = ? WHERE name = 'code_locks'", (json.dumps(locks),))
    db.commit()
    db.close()
    result = run(config)
    assert result.returncode == 2
    assert "select: selection.py" in result.stderr and "--redo" in result.stderr
    # Redoing that stage (and everything after it) is allowed.
    redo = run(config, "--redo", "select", "--yes", "--until", "select")
    assert redo.returncode == 0, redo.stdout + redo.stderr


def test_refuses_missing_videos_and_dirty_code_outside_tests(tmp_path):
    config = write_config(tmp_path, "guards")
    plain = subprocess.run([sys.executable, str(SCRIPT), "--config", str(config), "--allow_dirty",
                            "--no_progress"], capture_output=True, text=True, timeout=600, cwd=REPO)
    assert plain.returncode == 2 and "have no video" in plain.stderr
    real = write_config(tmp_path, "real", test_run=False)
    dirty = run(real)
    assert dirty.returncode == 2 and "only for test configs" in dirty.stderr
