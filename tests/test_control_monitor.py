"""Tests of pausing, freezing and stopping a run (src/control.py, src/runner.py), the
live status (src/live.py) and the monitor (scripts/monitor.py)."""

import json
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import checkpoint as ck
from control import Control, read_control, write_control
from live import LiveWriter
from runner import Progress, StopRequested, run_units


def _sleepy(task, state, report):  # noqa: ARG001 - runs in a worker
    time.sleep(task["seconds"])
    Path(task["out"]).write_text("done")
    return {"ok": True, "outputs": [], "info": {}}


def test_control_file_round_trip(tmp_path):
    assert read_control(tmp_path) == "run"                   # no file yet
    write_control(tmp_path, "freeze", "test")
    assert read_control(tmp_path) == "freeze"
    with pytest.raises(ValueError):
        write_control(tmp_path, "explode", "test")
    (tmp_path / "control.json").write_text("{not json")
    assert read_control(tmp_path) == "run"
    control = Control(tmp_path)
    write_control(tmp_path, "pause", "test")
    assert control.holding()
    control.reset()
    assert read_control(tmp_path) == "run"


def _count(db_path, status):
    db = sqlite3.connect(str(db_path), timeout=30)
    try:
        return db.execute("SELECT COUNT(*) FROM units WHERE status = ?", (status,)).fetchone()[0]
    except sqlite3.OperationalError:
        return 0
    finally:
        db.close()


def _run_in_thread(tmp_path, tasks, timeout=None, workers=1):
    result = {}

    def target():
        ledger = ck.Ledger(tmp_path / "state.sqlite")
        try:
            result["failed"] = run_units("t", tasks, "test_control_monitor:_sleepy", ledger,
                                         workers=workers, timeout=timeout, control=Control(tmp_path))
        except StopRequested:
            result["stopped"] = True
        finally:
            ledger.close()

    thread = threading.Thread(target=target)
    thread.start()
    return thread, result


def _wait_for(condition, limit=60.0):
    end = time.time() + limit
    while time.time() < end:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached")


def test_pause_holds_new_units_and_resume_finishes_them(tmp_path):
    write_control(tmp_path, "pause", "test")
    tasks = {f"u{i}": {"seconds": 0.05, "out": str(tmp_path / f"u{i}.txt")} for i in range(4)}
    thread, result = _run_in_thread(tmp_path, tasks, workers=2)
    time.sleep(2.0)
    assert not list(tmp_path.glob("u*.txt")), "a unit started while paused"
    write_control(tmp_path, "run", "test")
    thread.join(120)
    assert result == {"failed": 0} and len(list(tmp_path.glob("u*.txt"))) == 4


def test_freeze_suspends_workers_and_does_not_count_toward_the_timeout(tmp_path):
    db = tmp_path / "state.sqlite"
    tasks = {"u0": {"seconds": 1.0, "out": str(tmp_path / "u0.txt")}}
    thread, result = _run_in_thread(tmp_path, tasks, timeout=3.0)
    _wait_for(lambda: _count(db, "running") == 1)
    write_control(tmp_path, "freeze", "test")
    time.sleep(4.0)                       # longer than the timeout
    assert not (tmp_path / "u0.txt").exists(), "the worker kept running while frozen"
    write_control(tmp_path, "run", "test")
    thread.join(120)
    assert result == {"failed": 0}
    ledger = ck.Ledger(db)
    row = ledger.infos("t")[0]
    assert row["status"] == ck.DONE
    # The unit's own clock ran on while it was suspended; the timeout's didn't.
    assert row["seconds"] > 3.0


def test_stop_from_control_file_lets_running_units_finish(tmp_path):
    db = tmp_path / "state.sqlite"
    tasks = {f"u{i}": {"seconds": 1.0, "out": str(tmp_path / f"u{i}.txt")} for i in range(5)}
    thread, result = _run_in_thread(tmp_path, tasks)
    _wait_for(lambda: _count(db, "running") == 1)
    write_control(tmp_path, "stop", "test")
    thread.join(120)
    assert result == {"stopped": True}
    assert _count(db, "done") == 1 and _count(db, "pending") == 4


def test_live_status_and_monitor(tmp_path):
    import monitor

    ledger = ck.Ledger(tmp_path / "state.sqlite")
    ledger.add("pass1", ["engagenet/train/a", "engagenet/train/b", "engagenet/train/c"])
    ledger.start("pass1", "engagenet/train/a")
    ledger.finish("pass1", "engagenet/train/a", info={"status": "no_valid_frame"})
    ledger.start("pass1", "engagenet/train/b")
    ledger.fail("pass1", "engagenet/train/b", "timeout", info={"status": "timeout"})
    ledger.set_meta("complete_stages", [])
    progress = Progress(tmp_path / "progress.log", 8, enabled=False)
    progress.begin_stage(1, 8, "pass1", "pass1 clips", 3, 1, 1, "clips")
    progress.worker_busy(0, "engagenet/train/c", None)
    progress.inner_update(0, "reading", 2, 5)
    live = LiveWriter(tmp_path, progress, info={"config": "x"}).start()
    try:
        payload = monitor.status_payload(tmp_path)
        assert payload["running"] and payload["live"]["stage"] == "pass1"
        assert payload["live"]["workers"]["0"]["unit"] == "engagenet/train/c"
        assert payload["live"]["workers"]["0"]["inner"] == {"label": "reading", "i": 2, "total": 5}
        stages = {s["stage"]: s for s in payload["ledger"]["stages"]}
        assert (stages["pass1"]["done"], stages["pass1"]["failed"], stages["pass1"]["total"]) == (1, 1, 3)
        assert payload["ledger"]["exclusions"]["pass1"] == {"no_valid_frame": 1, "timeout": 1}
        assert payload["ledger"]["failures"][0]["key"] == "engagenet/train/b"
        assert any("pass1: start" in line for line in payload["log"])

        server = monitor.make_server(tmp_path, port=0, token="secret")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            page = urllib.request.urlopen(base + "/").read().decode()
            assert 'const TOKEN = "secret"' in page
            status = json.loads(urllib.request.urlopen(base + "/api/status").read())
            assert status["ledger"]["stages"][0]["total"] == 3

            def post(token, state="pause", host=None):
                request = urllib.request.Request(base + "/api/control", data=json.dumps({"state": state}).encode(),
                                                 headers={"X-Monitor-Token": token, "Content-Type": "application/json"},
                                                 method="POST")
                if host:
                    request.add_unredirected_header("Host", host)
                try:
                    return urllib.request.urlopen(request).status
                except urllib.error.HTTPError as error:
                    return error.code

            assert post("wrong") == 403 and read_control(tmp_path) == "run"
            assert post("secret", host="evil.example:80") == 403
            assert post("secret", state="explode") == 400
            assert post("secret") == 200 and read_control(tmp_path) == "pause"
        finally:
            server.shutdown()
            server.server_close()
    finally:
        live.stop("finished")
        ledger.close()
    final = json.loads((tmp_path / "live.json").read_text())
    assert final["ended"] and final["state"] == "finished"
    assert not monitor.status_payload(tmp_path)["running"]
