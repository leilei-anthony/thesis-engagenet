"""Checks a smoke run on real clips (configs/smoke.yaml), after it has passed assemble.

    python scripts/smoke_check.py --config configs/smoke.yaml

Checks, each reported as PASS, FAIL or INFO:
1. Outcomes: no clip failed with a hash mismatch or an error in pass 1, select or pass 2.
2. Arrays: 1,518 MediaPipe values (52 blendshapes in [0, 1], landmarks, pose), 1,280
   EmotiEffNet values, 48 x 48 crops and, for test clips, four occluded embeddings per
   frame, all finite where they should be, with as many rows as frame_index.csv.
3. Repeatability: three clips' first pass, and one test clip's second pass, rerun in this
   process with the workers' thread count (threads_per_worker), give identical arrays. With
   another thread count EmotiEffNet's sums run in another order, and the embeddings
   differ in the sixth decimal place.
4. Parity with the preliminary study (INFO): on EngageNet clips stored at 30 fps or less
   whose valid frames form one run, how often cp5 and cp7 choose the same video frames as
   data/processed/
   {5,7}-changepoint-*.csv. The preliminary study used MediaPipe 0.10.9 and this
   environment has a newer version, so small differences in the landmarks can move a peak.
   Skipped, with a note, when those files are not on disk.
5. Cost (INFO): seconds per clip in pass 1, seconds per frame in pass 2, peak memory of
   the workers, and a projection for the full study at the configured number of workers.

Writes ``<run_dir>/smoke_report.json``. Exits 1 if any check fails. No image is shown or
saved.
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from datasets import SPLITS, Clip, resolve_path  # noqa: E402
from feature_extraction import READ_FPS  # noqa: E402
from tables import read_table  # noqa: E402

RESULTS = []


def report(check, status, detail):
    RESULTS.append({"check": check, "status": status, "detail": detail})
    print(f"[{status}] {check}: {detail if isinstance(detail, str) else json.dumps(detail, default=str)}")


def ledger_rows(run_dir, stage):
    db = sqlite3.connect(str(Path(run_dir) / "state.sqlite"))
    try:
        rows = db.execute("SELECT key, status, info, message, seconds FROM units WHERE stage = ?", (stage,)).fetchall()
    finally:
        db.close()
    return [{"key": k, "status": s, "info": json.loads(i) if i else {}, "message": m or "", "seconds": sec}
            for k, s, i, m, sec in rows]


def check_outcomes(run_dir):
    bad = {}
    for stage in ("pass1", "select", "pass2"):
        counts = {}
        for row in ledger_rows(run_dir, stage):
            if row["status"] == "done":
                outcome = row["info"].get("status", "ok")
            elif row["message"] == "timeout":
                outcome = "timeout"
            elif "HashMismatch" in row["message"]:
                outcome = "hash_mismatch"
            else:
                outcome = "error"
            counts[outcome] = counts.get(outcome, 0) + 1
        report(f"outcomes {stage}", "INFO", counts)
        for outcome in ("hash_mismatch", "error"):
            if counts.get(outcome):
                bad[f"{stage} {outcome}"] = counts[outcome]
    report("no hash mismatch or error", "FAIL" if bad else "PASS", bad or "none")


def check_arrays(run_dir, datasets):
    from feature_extraction import BLENDSHAPE_NAMES, LEARNED_DIM, OCCLUSION_REGIONS, RAW_DIM

    problems = []
    for ds in datasets:
        for split in SPLITS:
            folder = Path(run_dir) / "features" / ds / split
            index = read_table(folder / "frame_index.csv")
            mp = np.load(folder / "mediapipe.npy", mmap_mode="r")
            learned = np.load(folder / "learned.npy", mmap_mode="r")
            crops = np.load(folder / "crops48.npy", mmap_mode="r")
            n = len(index)
            where = f"{ds}/{split}"
            if mp.shape != (n, RAW_DIM) or learned.shape != (n, LEARNED_DIM) or crops.shape != (n, 48, 48):
                problems.append(f"{where}: shapes {mp.shape} {learned.shape} {crops.shape}, {n} rows")
                continue
            found = ~index["face_missing"].to_numpy()
            blend = np.asarray(mp[found, :len(BLENDSHAPE_NAMES)])
            if len(blend) and (np.isnan(blend).any() or blend.min() < 0 or blend.max() > 1):
                problems.append(f"{where}: blendshapes outside [0, 1] or missing where a face was found")
            if not np.isfinite(np.asarray(learned)).all():
                problems.append(f"{where}: EmotiEffNet values not finite")
            stds = np.asarray(crops).reshape(n, -1).std(axis=1) if n else np.zeros(0)
            if (stds == 0).any():
                problems.append(f"{where}: {int((stds == 0).sum())} blank crops")
            detail = {"frames": n, "face_missing": int((~found).sum()),
                      "pose_missing": int(index["pose_missing"].sum())}
            if split == "test":
                occluded = np.load(folder / "learned_occluded.npy", mmap_mode="r")
                if occluded.shape != (n, len(OCCLUSION_REGIONS), LEARNED_DIM):
                    problems.append(f"{where}: occluded shape {occluded.shape}")
                elif n:
                    change = np.abs(np.asarray(occluded) - np.asarray(learned)[:, None, :]).mean(axis=(0, 2))
                    detail["mean_change_by_region"] = dict(zip(OCCLUSION_REGIONS, np.round(change, 4).tolist()))
                    if not np.isfinite(np.asarray(occluded)).all() or (change == 0).any():
                        problems.append(f"{where}: occluded embeddings not finite or unchanged")
            report(f"arrays {where}", "INFO", detail)
    report("array shapes and values", "FAIL" if problems else "PASS", problems or "as expected")


def _same(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and a.dtype == b.dtype and np.array_equal(a, b, equal_nan=a.dtype.kind == "f")


def check_repeatability(run_dir, config, clips):
    from feature_extraction import make_backend
    from stages.common import safe_name

    chosen = []
    for row in ledger_rows(run_dir, "pass1"):
        if row["status"] == "done" and row["info"].get("status") == "ok" and len(chosen) < 3:
            ds, split, cid = row["key"].split("/", 2)
            if not any(c[0] == ds for c in chosen) or len(chosen) == 2:
                chosen.append((ds, split, cid))
    import torch

    torch.set_num_threads(int(config.get("threads_per_worker", 1)))   # as in the workers
    backend = make_backend(config, "pass1")
    differences = []
    for ds, split, cid in chosen:
        clip = next(c for c in clips[ds][split] if c.clip_id == cid)
        again = backend.first_pass(clip)
        with np.load(Path(run_dir) / "pass1" / ds / split / (safe_name(cid) + ".npz")) as saved:
            for key in saved.files:
                if key != "seconds" and not _same(saved[key], again[key]):
                    differences.append(f"{ds}/{split}/{cid}: {key}")
    report("pass 1 repeats exactly", "FAIL" if differences else "PASS",
           differences or f"{len(chosen)} clips: {', '.join(c[2] for c in chosen)}")

    # One test clip's second pass, with the occluded embeddings.
    test_rows = [r for r in ledger_rows(run_dir, "pass2") if r["status"] == "done" and "/test/" in r["key"]]
    if not test_rows:
        report("pass 2 repeats exactly", "FAIL", "no test clip reached pass 2")
        return
    ds, split, cid = test_rows[0]["key"].split("/", 2)
    clip = next(c for c in clips[ds][split] if c.clip_id == cid)
    name = safe_name(cid)
    from stages.pass2 import union_frames

    frames = union_frames(json.loads((Path(run_dir) / "selections" / ds / split / (name + ".json")).read_text())["selections"])
    with np.load(Path(run_dir) / "pass1" / ds / split / (name + ".npz")) as p1:
        pass1 = {k: p1[k] for k in ("scanned_idx", "valid", "frame_hash", "landmarks")}
    again = make_backend(config, "pass2").second_pass(clip, frames, pass1, occlude=True)
    differences = []
    with np.load(Path(run_dir) / "pass2" / ds / split / (name + ".npz")) as saved:
        for key in saved.files:
            if not key.endswith("seconds") and not _same(saved[key], again[key]):
                differences.append(key)
    report("pass 2 repeats exactly", "FAIL" if differences else "PASS",
           differences or f"{ds}/{split}/{cid}, {len(frames)} frames")


def check_parity(run_dir, clips):
    if "engagenet" not in clips:
        report("parity with the preliminary study", "INFO", "no EngageNet clips in this run")
        return
    from stages.common import safe_name

    processed = REPO_ROOT / "data" / "processed"
    missing = [f"{k}-changepoint-{s}.csv" for k in (5, 7) for s in SPLITS
               if not (processed / f"{k}-changepoint-{s}.csv").exists()]
    if missing:
        report("parity with the preliminary study", "INFO",
               f"skipped: the preliminary study's frame choices are not in {processed} "
               f"(missing {', '.join(missing)})")
        return
    single_run = {row["key"].split("/", 2)[2] for row in ledger_rows(run_dir, "select")
                  if row["key"].startswith("engagenet/") and row["status"] == "done"
                  and row["info"].get("n_runs") == 1}
    out = {}
    for k in (5, 7):
        prelim = pd.concat([read_table(REPO_ROOT / "data" / "processed" / f"{k}-changepoint-{s}.csv",
                                       usecols=["source_video_path", "frame_id"]) for s in SPLITS])
        by_video = prelim.groupby("source_video_path")["frame_id"].apply(lambda s: sorted(int(v) for v in s))
        same, compared, overlap, resampled = 0, 0, [], 0
        for split in SPLITS:
            for clip in clips["engagenet"][split]:
                if clip.clip_id not in single_run or clip.video is None:
                    continue
                video = Path(clip.video).name
                if video not in by_video.index:
                    continue
                # Clips stored above 30 fps are now read at 30 fps, so their frames differ
                # from the preliminary study's by design.
                with np.load(Path(run_dir) / "pass1" / "engagenet" / split / (safe_name(clip.clip_id) + ".npz")) as p1:
                    if float(p1["fps"]) > READ_FPS:
                        resampled += 1
                        continue
                path = Path(run_dir) / "selections" / "engagenet" / split / (safe_name(clip.clip_id) + ".json")
                new = sorted(json.loads(path.read_text())["selections"][f"cp{k}"])
                old = by_video[video]
                compared += 1
                same += new == old
                overlap.append(len(set(new) & set(old)) / max(len(set(new) | set(old)), 1))
        out[f"cp{k}"] = {"clips_compared": compared, "identical": same,
                         "mean_jaccard": round(float(np.mean(overlap)), 3) if overlap else None,
                         "skipped_read_at_30_fps": resampled}
    report("parity with the preliminary study", "INFO", out)


def check_cost(run_dir, config, clips):
    pass1 = [r["info"].get("seconds") for r in ledger_rows(run_dir, "pass1")
             if r["status"] == "done" and r["info"].get("seconds")]
    p2 = [r["info"] for r in ledger_rows(run_dir, "pass2") if r["status"] == "done"]
    frames = sum(i["n_frames"] for i in p2) or 1
    workers = int(config.get("workers", 1))
    cost = {
        "pass1_seconds_per_clip": {"median": float(np.median(pass1)), "p95": float(np.percentile(pass1, 95)),
                                   "max": float(np.max(pass1))} if pass1 else None,
        "pass2_seconds_per_frame": {
            "mediapipe": sum(i["mp_seconds"] for i in p2) / frames,
            "emotieffnet": sum(i["learned_seconds"] for i in p2) / frames,
            "occluded_test_only": sum(i.get("occluded_seconds", 0) for i in p2) / frames},
        "pass2_frames_per_clip": frames / max(len(p2), 1),
    }
    live = Path(run_dir) / "live.json"
    if live.exists():
        cost["peak_rss_mb"] = json.loads(live.read_text()).get("peak_rss_mb")
    study = yaml.safe_load((REPO_ROOT / "configs" / "study.yaml").read_text(encoding="utf-8"))
    if pass1 and p2:
        n_full = 0
        for name, cfg in study["datasets"].items():
            from datasets import all_clips

            try:
                n_full += sum(len(v) for v in all_clips(name, cfg, REPO_ROOT).values())
            except (OSError, KeyError, ValueError):
                pass
        per_clip = (np.median(pass1) + cost["pass2_frames_per_clip"]
                    * (cost["pass2_seconds_per_frame"]["mediapipe"] + cost["pass2_seconds_per_frame"]["emotieffnet"]))
        cost["full_study_clips"] = n_full
        cost["extraction_hours_at_study_workers"] = round(n_full * per_clip / int(study["workers"]) / 3600, 1)
        cost["note"] = (f"measured with {workers} workers; per-clip times rise when more workers share "
                        "the CPU, so treat the projection as a lower bound. It uses the median clip. "
                        "Clips stored at 250 or 1,000 fps are read at 30 fps, but every stored frame is "
                        "still decoded, so their first pass takes about twice as long")
    report("cost", "INFO", cost)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True)
    parser.add_argument("--skip_repeat", action="store_true", help="skip the slow repeatability check")
    args = parser.parse_args(argv)
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    run_dir = resolve_path(config["run_dir"], REPO_ROOT)
    clips = {}
    for ds in config["datasets"]:
        clips[ds] = {s: [Clip(**{k: v for k, v in row.items()})
                         for row in read_table(run_dir / "clips" / f"{ds}_{s}.csv")
                         .astype(object).where(lambda f: f.notna(), None).to_dict("records")]
                     for s in SPLITS}
    check_outcomes(run_dir)
    check_arrays(run_dir, list(config["datasets"]))
    if not args.skip_repeat:
        check_repeatability(run_dir, config, clips)
    check_parity(run_dir, clips)
    check_cost(run_dir, config, clips)
    (run_dir / "smoke_report.json").write_text(json.dumps(RESULTS, indent=1, default=str) + "\n")
    failed = [r["check"] for r in RESULTS if r["status"] == "FAIL"]
    print(f"\n{len(failed)} checks failed" + (f": {', '.join(failed)}" if failed else "."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
