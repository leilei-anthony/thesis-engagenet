"""The landmark check's viewer (scripts/landmark_check.py), without opening a window.

A small run folder is made by hand: a made-up video (numbered gray frames, no person),
first-pass files, selections and a ledger in which the select stage is complete.
"""

import csv
import json

import cv2
import numpy as np
import pytest
import yaml
from scipy.stats import binomtest

import landmark_check as lc
from checkpoint import Ledger
from feature_extraction import N_LANDMARKS, POSE_DIM, frame_hash

N_FRAMES = 24
SCANNED = np.arange(0, N_FRAMES, 2)
INVALID_FRAME = 6                                    # scanned, but not a valid frame
SELECTIONS = {"cp5": [0, 4, 8], "rand3": {"1": [2, 10], "2": [0, 12]}}
UNION = [0, 2, 4, 8, 10, 12]
CLIPS = {"train": ["a", "b", "c"], "validation": ["d"], "test": ["e", "f"]}
EXCLUDED = "c"                                       # had no k-BOCPD peak


def make_video(path):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (96, 72))
    for i in range(N_FRAMES):
        frame = np.full((72, 96, 3), 8 * i, dtype=np.uint8)
        cv2.putText(frame, str(i), (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        writer.write(frame)
    writer.release()


def decoded_hashes(path):
    cap = cv2.VideoCapture(str(path))
    hashes = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        hashes.append(frame_hash(frame))
    cap.release()
    return hashes


def set_complete(run_dir, stages):
    ledger = Ledger(run_dir / "state.sqlite")
    ledger.set_meta("complete_stages", list(stages))
    ledger.close()


@pytest.fixture
def run_dir(tmp_path):
    run = tmp_path / "run"
    video = tmp_path / "clip.avi"
    make_video(video)
    hashes = decoded_hashes(video)
    assert len(hashes) == N_FRAMES
    rng = np.random.default_rng(0)
    ledger = Ledger(run / "state.sqlite")
    for split, ids in CLIPS.items():
        (run / "clips").mkdir(parents=True, exist_ok=True)
        with open(run / "clips" / f"toy_{split}.csv", "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["dataset", "split", "clip_id", "participant", "level", "video"])
            for cid in ids:
                writer.writerow(["toy", split, cid, "p" + cid, 2, str(video)])
        for cid in ids:
            valid = SCANNED != INVALID_FRAME
            pose = rng.uniform(0.2, 0.8, (len(SCANNED), POSE_DIM))
            pose[:, 3::4] = 0.9
            (run / "pass1" / "toy" / split).mkdir(parents=True, exist_ok=True)
            np.savez(run / "pass1" / "toy" / split / f"{cid}.npz", scanned_idx=SCANNED.astype(np.int32),
                     valid=valid, frame_hash=np.array([hashes[i] for i in SCANNED], dtype=np.uint64),
                     landmarks=rng.uniform(0.3, 0.7, (int(valid.sum()), N_LANDMARKS, 2)).astype(np.float32),
                     pose=pose.astype(np.float32))
            (run / "selections" / "toy" / split).mkdir(parents=True, exist_ok=True)
            (run / "selections" / "toy" / split / f"{cid}.json").write_text(
                json.dumps({"clip_id": cid, "selections": SELECTIONS}))
            key = f"toy/{split}/{cid}"
            ledger.add("select", [key])
            ledger.start("select", key)
            ledger.finish("select", key, info={"status": "no_bocpd_peak" if cid == EXCLUDED else "ok"})
    ledger.close()
    set_complete(run, ["pass1", "cues", "selectors", "select"])
    return run


def write_config(tmp_path, run_dir):
    path = tmp_path / "check.yaml"
    path.write_text(yaml.safe_dump({"run_dir": str(run_dir), "datasets": {"toy": {}}}))
    return path


def test_the_sample_comes_from_the_frames_pass2_will_extract_and_is_kept(run_dir):
    sample = lc.load_or_draw_sample(run_dir, ["toy"], 1, n=5)
    per_split = {s: [r for r in sample if r["split"] == s] for s in CLIPS}
    assert {s: len(rows) for s, rows in per_split.items()} == {"train": 5, "validation": 5, "test": 5}
    assert all(r["clip_id"] != EXCLUDED and int(r["frame_idx"]) in UNION for r in sample)
    assert len({lc.frame_key(r) for r in sample}) == len(sample)
    # Saved before any rating, and read back rather than drawn again.
    assert lc.load_or_draw_sample(run_dir, ["toy"], 1, n=2) == sample
    # The same draw every time it is made.
    pairs = [(c, f) for c in ("a", "b") for f in UNION]
    assert lc.draw(pairs, 1, "toy", "train", n=5) == lc.draw(list(reversed(pairs)), 1, "toy", "train", n=5)


def test_round_two_draws_only_new_frames(run_dir):
    first = lc.load_or_draw_sample(run_dir, ["toy"], 1, n=4)
    second = lc.load_or_draw_sample(run_dir, ["toy"], 2, n=4)
    assert not {lc.frame_key(r) for r in first} & {lc.frame_key(r) for r in second}
    # Validation has one clip, so 6 frames: round 1 took 4, round 2 gets the other 2.
    assert len([r for r in second if r["split"] == "validation"]) == 2
    # --exclude leaves out frames rated in another run folder.
    pairs = [("d", f) for f in UNION]
    assert sorted(lc.draw(pairs, 1, "toy", "validation", exclude=pairs[:5], n=4)) == [("d", 12)]


def test_it_refuses_to_start_before_selection_is_complete(run_dir, tmp_path, capsys):
    set_complete(run_dir, ["pass1", "cues"])
    with pytest.raises(lc.Refused):
        lc.load_or_draw_sample(run_dir, ["toy"], 1)
    assert lc.main(["--config", str(write_config(tmp_path, run_dir))]) == lc.EXIT_REFUSED
    assert "Run run_pipeline.py --until select first" in capsys.readouterr().err
    assert not (lc.check_dir(run_dir) / "round1_sample.csv").exists()


def test_each_frame_is_the_one_the_first_pass_read(run_dir, tmp_path):
    video = tmp_path / "clip.avi"
    hashes = decoded_hashes(video)
    for index in (0, 5, 12, N_FRAMES - 1):
        assert frame_hash(lc.frame_from_start(video, index)) == hashes[index]
        seeked = lc.seek_frame(video, index)
        assert seeked is not None and frame_hash(seeked) == hashes[index]
    with pytest.raises(lc.FrameMismatch):
        lc.read_frame(video, 4, hashes[5])
    videos = lc.clip_videos(run_dir, ["toy"])
    row = {"dataset": "toy", "split": "train", "clip_id": "a", "frame_idx": "8"}
    item = lc.load_item(run_dir, row, videos)
    assert frame_hash(item["frame"]) == hashes[8]
    assert item["landmarks"].shape == (N_LANDMARKS, 2) and item["pose"].shape == (8, 4)
    with pytest.raises(lc.FrameMismatch):
        lc.load_item(run_dir, dict(row, frame_idx=str(INVALID_FRAME)), videos)


def test_the_overlay_is_drawn_only_when_asked(run_dir):
    videos = lc.clip_videos(run_dir, ["toy"])
    item = lc.load_item(run_dir, {"dataset": "toy", "split": "test", "clip_id": "e", "frame_idx": "10"}, videos)
    plain = lc.render(item, zoom=False, overlay=False)
    marked = lc.render(item, zoom=False, overlay=True)
    posed = lc.render(item, zoom=False, overlay=False, pose=True)
    assert plain.shape == marked.shape == posed.shape and plain.dtype == np.uint8
    assert (plain != marked).any() and (plain != posed).any()
    # Without the overlay the picture is the frame itself, scaled.
    scale = min(lc.MAX_W / 96, lc.MAX_H / 72)
    size = (int(round(96 * scale)), int(round(72 * scale)))
    expected = cv2.resize(item["frame"], size, interpolation=cv2.INTER_LINEAR)
    assert np.array_equal(plain[lc.HEADER:lc.HEADER + size[1], :size[0]], expected)
    # The face view is square.
    x0, y0, x1, y1 = lc.view_box(item, zoom=True)
    assert x1 - x0 == y1 - y0 and 0 <= x0 and x1 <= 96 and 0 <= y0 and y1 <= 72


def test_ratings_are_saved_at_every_key_and_the_check_resumes(run_dir):
    sample = lc.load_or_draw_sample(run_dir, ["toy"], 1, n=3)
    videos = lc.clip_videos(run_dir, ["toy"])
    loaded, saves = [], []

    def load(row):
        loaded.append(row)
        return lc.load_item(run_dir, row, videos)

    def save(ratings):
        saves.append(len(ratings))
        lc.save_ratings(run_dir, 1, sample, ratings)

    keys = iter(["1", "3", "back", "2", "z", "h", "p", "x", "2", "quit"])
    ratings = lc.rate(sample, {}, save, load, show=lambda picture: None, next_key=lambda: next(keys))
    assert [ratings[lc.frame_key(r)]["rating"] for r in sample[:3]] == ["correct", "partly misplaced",
                                                                          "partly misplaced"]
    assert saves == [1, 2, 2, 3]
    # Read back from disk, it starts at the first frame not rated, and a closed window
    # (None) ends it.
    again = lc.read_ratings(run_dir, 1)
    assert again.keys() == ratings.keys()
    loaded.clear()
    lc.rate(sample, again, save, load, show=lambda picture: None, next_key=lambda: None)
    assert loaded == [sample[3]]
    # Once every frame is rated, rating keys do nothing until B goes back.
    full = {lc.frame_key(r): {**r, "rating": "correct", "rated_at": ""} for r in sample}
    keys = iter(["3", "back", "3", "quit"])
    lc.rate(sample, full, save, load, show=lambda picture: None, next_key=lambda: next(keys))
    assert full[lc.frame_key(sample[-1])]["rating"] == "failed"
    assert sum(r["rating"] == "failed" for r in full.values()) == 1


def test_the_summary_flags_more_than_ten_failed_frames_in_a_hundred():
    sample, ratings = [], {}
    for split, failed, rated in (("train", 11, 100), ("validation", 10, 100), ("test", 2, 50)):
        for i in range(100):
            row = {"dataset": "toy", "split": split, "clip_id": f"c{i}", "frame_idx": "0"}
            sample.append(row)
            if i < rated:
                rating = "failed" if i < failed else ("partly misplaced" if i % 2 else "correct")
                ratings[lc.frame_key(row)] = {**row, "rating": rating}
    summary = {e["split"]: e for e in lc.summarize(sample, ratings)}
    assert summary["train"]["over_limit"] and not summary["validation"]["over_limit"]
    assert summary["train"]["failed"] == 11 and summary["train"]["rated"] == 100
    ci = binomtest(11, 100).proportion_ci(confidence_level=0.95, method="exact")
    assert summary["train"]["ci95"] == pytest.approx([ci.low, ci.high])
    assert not summary["test"]["complete"] and summary["test"]["rated"] == 50
    text = lc.summary_text(list(summary.values()), 1)
    assert "over the limit" in text and "toy train" in text and "Not finished: 50 frames" in text


def test_summary_from_the_command_line(run_dir, tmp_path, capsys):
    sample = lc.load_or_draw_sample(run_dir, ["toy"], 1)
    ratings = {lc.frame_key(r): {**r, "rating": "correct", "rated_at": ""} for r in sample}
    lc.save_ratings(run_dir, 1, sample, ratings)
    assert lc.main(["--config", str(write_config(tmp_path, run_dir)), "--summary"]) == 0
    out = capsys.readouterr().out
    assert "pass 2 can start" in out
    saved = json.loads((lc.check_dir(run_dir) / "round1_summary.json").read_text())
    assert [e["rated"] for e in saved] == [12, 6, 12]
