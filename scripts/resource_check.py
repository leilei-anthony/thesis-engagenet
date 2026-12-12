"""Time and peak memory of the largest training units, at the real clip counts (B7 of the
11 Dec review), to choose ``train_workers`` and ``threads_per_worker``.

    python scripts/resource_check.py [--threads 2] [--out artifacts/resource_check]

It writes a made-up feature store of EngageNet's real size (7,879 / 1,071 / 2,256 clips,
91 / 11 / 26 participants) holding only the 7 frames that cp7 picks per clip, then runs
the training unit of the pipeline (``stages.train.unit``) for each arm and classifier with
the ``concat`` combination, the widest input (7 x 1,520 values on the MediaPipe arm), each
in a fresh process so its peak memory can be read. No video and no real feature is used.
The made-up features carry a weak label signal, so the classifiers train as they would on
real data rather than stopping at once.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

SPLITS = {"train": (7879, 91), "validation": (1071, 11), "test": (2256, 26)}
K = 7


def build_store(out):
    import pandas as pd

    from feature_extraction import LEARNED_DIM, RAW_DIM

    rng = np.random.default_rng(0)
    direction = {"mediapipe": rng.normal(size=RAW_DIM), "learned": rng.normal(size=LEARNED_DIM)}
    for split, (n, participants) in SPLITS.items():
        folder = out / "features" / "engagenet" / split
        if (folder / "common_clips.txt").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        clip_ids = [f"p{i % participants:03d}_c{i:05d}" for i in range(n)]
        level = rng.choice(4, size=n, p=[0.05, 0.15, 0.45, 0.35])
        y = (level == 3).astype(float)
        rows, selections = [], {}
        for i, cid in enumerate(clip_ids):
            frames = sorted(rng.choice(np.arange(0, 300, 2), size=K, replace=False).tolist())
            selections[cid] = {"cp7": frames}
            rows += [{"clip_id": cid, "frame_idx": f, "scan_pos": f // 2, "pose_missing": False,
                      "face_missing": False, "mp_seconds": 0.0, "learned_seconds": 0.0} for f in frames]
        label = np.repeat(y, K)[:, None]
        for arm, name, dim in (("mediapipe", "mediapipe.npy", RAW_DIM), ("learned", "learned.npy", LEARNED_DIM)):
            x = rng.normal(size=(n * K, dim)).astype(np.float32) + 0.15 * label * direction[arm][None, :]
            np.save(folder / name, x.astype(np.float32))
        pd.DataFrame(rows).to_csv(folder / "frame_index.csv", index=False)
        pd.DataFrame({"clip_id": clip_ids, "participant": [c.split("_")[0] for c in clip_ids],
                      "level": level}).to_csv(folder / "clips.csv", index=False)
        (folder / "selections.json").write_text(json.dumps(selections))
        (folder / "common_clips.txt").write_text("".join(c + "\n" for c in clip_ids))


def run_one(out, arm, classifier, combination, threads):
    import psutil

    from stages.train import unit
    from workers import init_torch

    state = init_torch(threads)
    from runner import _limit_threads

    _limit_threads(threads)
    task = {"run_dir": str(out), "arm": arm, "condition": "cp7", "combination": combination, "version": 1,
            "classifiers": [classifier], "threads": threads,
            "outputs": {classifier: f"predictions/{arm}_{classifier}_{combination}.csv"},
            "features": {s: str(out / "features" / "engagenet" / s) for s in SPLITS}}
    start = time.perf_counter()
    result = unit(task, state, lambda *a: None)
    seconds = time.perf_counter() - start
    memory = psutil.Process().memory_info()
    peak = getattr(memory, "peak_wset", None) or memory.rss       # Windows keeps the peak
    if sys.platform != "win32":
        import resource

        scale = 1 if sys.platform == "darwin" else 1024
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale
    print(json.dumps({"arm": arm, "classifier": classifier, "combination": combination, "threads": threads,
                      "seconds": round(seconds, 1), "peak_gb": round(peak / 2**30, 2),
                      "info": result["info"]["classifiers"][classifier]}, default=str))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(REPO_ROOT / "artifacts" / "resource_check"))
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--combination", default="concat")
    parser.add_argument("--one", nargs=2, metavar=("ARM", "CLASSIFIER"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    out = Path(args.out)
    if args.one:
        run_one(out, args.one[0], args.one[1], args.combination, args.threads)
        return 0
    build_store(out)
    env = {**os.environ, **{v: str(args.threads) for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                                           "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}}
    results = []
    for arm in ("mediapipe", "learned"):
        for classifier in ("mlp", "svm", "rf"):
            done = subprocess.run([sys.executable, __file__, "--out", str(out), "--threads", str(args.threads),
                                   "--combination", args.combination, "--one", arm, classifier],
                                  capture_output=True, text=True, env=env)
            if done.returncode != 0:
                print(f"{arm} {classifier} failed:\n{done.stderr[-2000:]}")
                continue
            line = json.loads(done.stdout.strip().splitlines()[-1])
            results.append(line)
            print(f"{arm:9s} {classifier:3s} {args.combination}: {line['seconds']:7.1f} s, peak {line['peak_gb']:.2f} GB")
    (out / f"report_{args.combination}_t{args.threads}.json").write_text(json.dumps(results, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
