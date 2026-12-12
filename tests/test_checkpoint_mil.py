"""Tests of the stop-and-continue machinery, the dataset adapters and the learned
selector."""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import checkpoint as ck
from datasets import Clip, daisee_clips, engagenet_clips, engagenet_participant, take_subset
from runner import run_units


# -- ledger and atomic writes ------------------------------------------------------------

def test_atomic_write_leaves_no_partial_file(tmp_path):
    path = tmp_path / "a" / "x.npz"
    ck.atomic_save_npz(path, v=np.arange(3))
    assert np.load(path)["v"].tolist() == [0, 1, 2]
    assert not list(path.parent.glob("*.tmp-*"))
    # A crash between writing the temporary file and renaming it leaves only the temp.
    stray = path.with_name(path.name + ck.TMP_MARK + "123")
    stray.write_bytes(b"partial")
    assert ck.remove_temp_files(tmp_path) == 1
    assert path.exists() and not stray.exists()


def test_atomic_npy_writer(tmp_path):
    with ck.AtomicNpyWriter(tmp_path / "m.npy", (4, 3), np.float16) as m:
        m.append(np.full((1, 3), 1.5))
        m.append(np.full((3, 3), 2.0))
    loaded = np.load(tmp_path / "m.npy")
    assert loaded.dtype == np.float16 and loaded.shape == (4, 3) and loaded.sum() == 22.5
    np.testing.assert_array_equal(np.load(tmp_path / "m.npy", mmap_mode="r")[0], [1.5, 1.5, 1.5])
    # The file can be replaced while nothing maps it (it failed on Windows with a memory map).
    with ck.AtomicNpyWriter(tmp_path / "m.npy", (1, 3), np.float16) as m:
        m.append(np.zeros((1, 3)))
    assert np.load(tmp_path / "m.npy").shape == (1, 3)
    # A crash, too few rows or too many rows leave nothing behind.
    with pytest.raises(RuntimeError):
        with ck.AtomicNpyWriter(tmp_path / "n.npy", (2, 2), np.float32) as m:
            m.append(np.zeros((1, 2)))
            raise RuntimeError("crash")
    with pytest.raises(ValueError, match="1 rows written"):
        with ck.AtomicNpyWriter(tmp_path / "n.npy", (2, 2), np.float32) as m:
            m.append(np.zeros((1, 2)))
    with pytest.raises(ValueError, match="more than"):
        with ck.AtomicNpyWriter(tmp_path / "n.npy", (2, 2), np.float32) as m:
            m.append(np.zeros((3, 2)))
    assert not list(tmp_path.glob("n.npy*"))


def test_read_table_keeps_numeric_ids_as_text(tmp_path):
    from tables import read_table

    path = tmp_path / "clips.csv"
    ck.atomic_write_csv(path, pd.DataFrame({"clip_id": ["0100000003", "5000441001"],
                                            "participant": ["010000", "500044"], "level": [3, 2]}))
    frame = read_table(path)
    assert frame["clip_id"].tolist() == ["0100000003", "5000441001"]
    assert frame["participant"].tolist() == ["010000", "500044"]
    assert frame["level"].tolist() == [3, 2]


def test_ledger_lifecycle(tmp_path):
    ledger = ck.Ledger(tmp_path / "state.sqlite")
    ledger.add("s", ["a", "b", "c"])
    ledger.add("s", ["a"])                      # registering again changes nothing
    assert ledger.counts("s")["total"] == 3
    ledger.start("s", "a")
    ledger.finish("s", "a", outputs=["out/a.txt"])
    ledger.start("s", "b")                      # interrupted: left running
    ledger.start("s", "c")
    ledger.fail("s", "c", "boom")
    ledger.close()
    ledger = ck.Ledger(tmp_path / "state.sqlite")
    assert ledger.reset_interrupted() == 1
    assert ledger.todo("s") == ["b", "c"]       # c failed once: one retry left
    assert ledger.verify_outputs(tmp_path) == 1  # a's output is missing
    assert ledger.todo("s") == ["a", "b", "c"]
    ledger.start("s", "c")
    ledger.fail("s", "c", "boom again")
    assert "c" not in ledger.todo("s")          # two attempts used


def test_interrupted_unit_keeps_its_retry(tmp_path):
    """Being stopped (power cut, kill) doesn't use up a unit's attempts."""
    path = tmp_path / "state.sqlite"
    for _ in range(5):                          # interrupted five times while running
        ledger = ck.Ledger(path)
        ledger.add("s", ["a"])
        ledger.reset_interrupted()
        ledger.start("s", "a")
        ledger.close()
    ledger = ck.Ledger(path)
    ledger.reset_interrupted()
    ledger.start("s", "a")
    ledger.fail("s", "a", "a real failure")
    assert ledger.todo("s") == ["a"]            # its one retry is still there


def _square(task, state, report):  # noqa: ARG001
    path = Path(task["out"])
    if task.get("fail") and not path.with_suffix(".seen").exists():
        path.with_suffix(".seen").write_text("x")
        raise ValueError("transient")
    ck.atomic_write_text(path, str(task["x"] ** 2))
    return {"ok": True, "outputs": [path.name], "info": {"x": task["x"]}}


def test_run_units_retries_failures_once(tmp_path):
    ledger = ck.Ledger(tmp_path / "state.sqlite")
    tasks = {f"u{i}": {"x": i, "out": str(tmp_path / f"u{i}.txt"), "fail": i == 2} for i in range(4)}
    failed = run_units("sq", tasks, "test_checkpoint_mil:_square", ledger)
    assert failed == 0
    assert (tmp_path / "u3.txt").read_text() == "9"
    assert ledger.counts("sq")["done"] == 4


def test_run_units_in_worker_processes(tmp_path):
    ledger = ck.Ledger(tmp_path / "state.sqlite")
    tasks = {f"u{i}": {"x": i, "out": str(tmp_path / f"u{i}.txt")} for i in range(6)}
    assert run_units("sq", tasks, "test_checkpoint_mil:_square", ledger, workers=2) == 0
    assert sorted(p.read_text() for p in tmp_path.glob("u*.txt")) == sorted(str(i * i) for i in range(6))


def test_manifest_refuses_changes(tmp_path):
    ledger = ck.Ledger(tmp_path / "state.sqlite")
    base = {"code": {"commit": "abc", "dirty": False, "dirty_files": []},
            "config_sha256": "c1", "libraries": {"numpy": "2"}, "data": {"d": "h1"}}
    assert ck.check_or_record_manifest(ledger, base) is False
    # A new commit doesn't stop a resume (each stage's code is checked by codelock), but
    # every session's commit is recorded.
    assert ck.check_or_record_manifest(ledger, {**base, "code": {**base["code"], "commit": "def"}}) is True
    assert [s["commit"] for s in ledger.get_meta("sessions")] == ["abc", "def"]
    with pytest.raises(ck.ManifestMismatch, match="numpy"):
        ck.check_or_record_manifest(ledger, {**base, "libraries": {"numpy": "3"}})
    with pytest.raises(ck.ManifestMismatch, match="config"):
        ck.check_or_record_manifest(ledger, {**base, "config_sha256": "c2"})
    with pytest.raises(ck.ManifestMismatch, match="data"):
        ck.check_or_record_manifest(ledger, {**base, "data": {"d": "h2"}})
    dirty = {**base, "code": {**base["code"], "dirty": True, "dirty_files": [" M src/x.py"]}}
    with pytest.raises(ck.ManifestMismatch, match="uncommitted"):
        ck.check_or_record_manifest(ledger, dirty)


def test_config_hash_ignores_only_where_and_how_many_processes():
    config = {"run_dir": "a", "workers": 8, "train_workers": 4, "threads_per_worker": 2,
              "study": {"versions": [1, 2, 3, 4, 5]}}
    same = {**config, "run_dir": "/elsewhere", "workers": 2, "train_workers": 1}
    assert ck.config_sha256(same) == ck.config_sha256(config)
    assert ck.config_sha256({**config, "threads_per_worker": 1}) != ck.config_sha256(config)
    assert ck.config_sha256({**config, "study": {"versions": [1]}}) != ck.config_sha256(config)


def test_library_versions_import_nothing():
    import subprocess
    import sys

    code = ("import sys; sys.path.insert(0, 'src'); import checkpoint; v = checkpoint.library_versions(); "
            "assert 'torch' not in sys.modules and 'cv2' not in sys.modules, 'imported'; "
            "assert v['numpy'] and v['torch'] and v['scikit-learn'], v")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).resolve().parents[1])


# -- dataset adapters --------------------------------------------------------------------

def test_engagenet_adapter(tmp_path):
    (tmp_path / "videos" / "Test").mkdir(parents=True)
    (tmp_path / "videos" / "Test" / "subject_105_abc_vid_0_0.mp4").write_bytes(b"")
    labels = pd.DataFrame({"chunk": ["subject_105_abc_vid_0_0.mp4", "subject_106_x_vid_1_0.mp4",
                                     "subject_107_y_vid_0_1.mp4"],
                           "label": ["Highly-Engaged", "Barely-engaged", "SNP(Subject Not Present)"]})
    labels.to_csv(tmp_path / "test.csv", index=False)
    cfg = {"adapter": "engagenet", "videos": str(tmp_path / "videos"),
           "labels": {"test": str(tmp_path / "test.csv")}}
    clips = engagenet_clips("engagenet", cfg, tmp_path, "test")
    assert [c.clip_id for c in clips] == ["subject_105_abc_vid_0_0.mp4", "subject_106_x_vid_1_0.mp4"]
    assert clips[0].participant == "subject_105" and clips[0].y == 1 and clips[1].level == 1
    assert clips[0].video is not None and clips[1].video is None
    assert engagenet_participant("subject_7_q_vid_0_0.mp4") == "subject_7"


def test_daisee_adapter_takes_listed_and_labeled_clips(tmp_path):
    root = tmp_path / "DAiSEE"
    (root / "DataSet" / "Test" / "500044" / "5000441001").mkdir(parents=True)
    (root / "DataSet" / "Test" / "500044" / "5000441001" / "5000441001.avi").write_bytes(b"")
    (root / "DataSet" / "Test" / "500044" / "5000441002").mkdir(parents=True)
    (root / "DataSet" / "Test" / "500044" / "5000441002" / "5000441002.mp4").write_bytes(b"")
    (root / "DataSet" / "Test.txt").write_text("5000441001.avi\n5000441002.avi\n5000441003.avi\n")
    (root / "Labels").mkdir()
    # The test label file also repeats a validation clip, which must be ignored.
    (root / "Labels" / "TestLabels.csv").write_text(
        "ClipID,Boredom,Engagement,Confusion,Frustration \n"
        "5000441001.avi,0,3,0,0\n5000441002.avi,1,2,0,0\n9999999999.avi,0,1,0,0\n")
    clips = daisee_clips("daisee", {"adapter": "daisee", "root": str(root)}, tmp_path, "test")
    assert [c.clip_id for c in clips] == ["5000441001", "5000441002"]
    assert [c.level for c in clips] == [3, 2]
    assert {c.participant for c in clips} == {"500044"}
    assert clips[1].video.endswith(".mp4")


# -- learned selector -------------------------------------------------------------------

def test_subset_takes_first_participants_with_videos():
    clips = [Clip("d", "train", f"{p}_{c}", p, 1, None if (p, c) in {("p1", 0), ("p2", 0), ("p2", 1)}
                  else f"/v/{p}_{c}.mp4")
             for p in ("p3", "p1", "p2", "p0") for c in range(3)]
    clips = [c for c in clips if not (c.participant == "p0")]   # p0 has no clips at all
    clips += [Clip("d", "train", "p0_0", "p0", 1, None)]        # and p0's only clip has no video
    taken = take_subset(clips, {"participants": {"train": 2}, "clips_per_participant": 1}, "train")
    # p0 has no video, so the first two participants with one are p1 and p2. p2's only video is p2_2.
    assert [c.clip_id for c in taken] == ["p1_1", "p2_2"]


def test_peak_memory_is_kept_per_process():
    from live import Resources
    r = Resources()
    if r.psutil is None:
        pytest.skip("psutil is not installed")
    first = r.measure([])["peak_rss_mb"]["main"]
    blob = bytearray(200 * 2**20)        # 200 MB more while it is measured
    blob[::4096] = b"x" * len(blob[::4096])
    second = r.measure([])["peak_rss_mb"]["main"]
    del blob
    third = r.measure([])["peak_rss_mb"]["main"]
    assert second > first + 150 and third == second


def test_participant_folds_are_balanced_and_seeded():
    from selector_mil import participant_folds

    counts = {f"p{i}": 10 + i for i in range(20)}
    folds = participant_folds(counts, 42)
    load = np.bincount([folds[p] for p in counts], weights=[counts[p] for p in counts])
    assert len(load) == 5 and load.max() - load.min() <= 30
    assert folds == participant_folds(counts, 42)
    assert folds != participant_folds(counts, 43)


def test_attention_weights_sum_to_one_and_ignore_padding():
    import torch

    from selector_mil import GatedAttentionMIL

    torch.manual_seed(0)
    model = GatedAttentionMIL(input_dim=5)
    x = torch.randn(2, 4, 5)
    mask = torch.tensor([[True, True, True, False], [True, True, False, False]])
    _, w = model(x, mask)
    np.testing.assert_allclose(w.sum(dim=1).detach().numpy(), [1, 1], atol=1e-6)
    assert float(w[0, 3]) == 0 and float(w[1, 2:].sum()) == 0
    x2 = x.clone()
    x2[0, 3] = 100.0
    _, w2 = model(x2, mask)
    torch.testing.assert_close(w, w2)


def test_selector_learns_a_planted_frame():
    """Bags of noise frames; in each bag one frame carries the label. The trained
    attention should peak on that frame far more often than chance."""
    import torch

    from selector_mil import INPUT_DIM, Bags, attention_weights, train_selector

    torch.use_deterministic_algorithms(True)
    rng = np.random.default_rng(0)
    n_bags, length = 240, 20
    y = rng.integers(0, 2, n_bags)
    planted = rng.integers(0, length, n_bags)
    x = rng.normal(0, 1, size=(n_bags * length, INPUT_DIM)).astype(np.float32)
    for i in range(n_bags):
        x[i * length + planted[i], :20] += 3.0 if y[i] else -3.0
    offsets = np.arange(n_bags + 1) * length
    bags = Bags(x, offsets, [f"c{i}" for i in range(n_bags)])
    model, history = train_selector(bags, y, list(range(160)), list(range(160, 200)), seed=42)
    weights = attention_weights(model, bags, list(range(200, 240)))
    hits = np.mean([int(np.argmax(w)) == planted[200 + i] for i, w in enumerate(weights)])
    assert hits > 0.5 > 1 / length
    assert history["best_epoch"] >= 1


def test_no_files_are_left_open(tmp_path):
    ck.atomic_write_json(tmp_path / "x.json", {"a": np.int64(1), "b": np.float32(0.5)})
    assert (tmp_path / "x.json").read_text().strip().startswith("{")
    os.remove(tmp_path / "x.json")
