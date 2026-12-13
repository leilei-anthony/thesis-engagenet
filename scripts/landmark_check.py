"""The landmark check of Section 4.3: 100 selected frames per split of each dataset,
shown with their landmarks, each rated correct, partly misplaced or failed.

    python scripts/landmark_check.py --config configs/study.yaml             # rate (resumes)
    python scripts/landmark_check.py --config configs/study.yaml --summary   # the result
    python scripts/landmark_check.py --config configs/study.yaml --round 2   # 100 new frames per split

Run it after the select stage (``run_pipeline.py --until select``) and before pass 2.

The frames. The selected frames of a split are the frames pass 2 will extract: for each
clip that passed selection, the union of the frames chosen by every condition and
version. 100 are drawn at random from each split, uniformly over (clip, frame) pairs,
with a seed made of SEED, the round, the dataset and the split, so the draw is the same
every time it is made. The draw is saved before any rating, and never drawn again. Round
2 draws 100 new frames per split, leaving out every frame drawn in an earlier round in
the same run folder and every frame listed in the files given with ``--exclude`` (for a
check repeated in a new run folder).

The window. Each frame is read from its video and checked against the first pass's hash
of that frame, so the landmarks are drawn on the frame they were found in. It shows the
first-pass face landmarks (green dots, with the outlines of the face, eyes and lips),
zoomed to the face. The clip's engagement level is not shown.

Keys:
    1  correct           the mesh follows the face: outline, eyes, brows, nose and mouth
    2  partly misplaced  the mesh is on the face, but a part of it is visibly off
                         (an eye, the brows, the mouth or the jaw line)
    3  failed            the mesh is not on the face, or most of it is off
    B or Backspace  back one frame, to change its rating
    Z  the whole frame or the face        H  hide the overlay, to see the face under it
    P  the eight pose keypoints on or off  Q or Esc  quit (every rating is already saved)

What it writes, under ``<run_dir>/checks/landmark_check/`` (local only, never committed):
``round<r>_sample.csv`` (the draw), ``round<r>_ratings.csv`` (one row per rated frame,
saved after every key press, so the check can be stopped and resumed at any time) and
``round<r>_summary.json``. No frame or overlay is saved: the window shows them from
memory only (Section 4.8). Don't take screenshots of it.

The summary gives, for each split, the count of each rating, the share of failed frames
with its exact (Clopper-Pearson) 95% confidence interval, and whether more than 10 of
the 100 frames failed, the limit of Section 4.3.
"""

import argparse
import csv
import json
import os
import sqlite3
import sys
import time
import urllib.request
import zlib
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml  # noqa: E402

from datasets import SPLITS, resolve_path  # noqa: E402
from feature_extraction import (  # noqa: E402
    FACE_OVAL, REGION_POLYGONS, VISIBILITY_THRESHOLD, frame_hash, landmark_box,
)
from stages.clipsets import clip_outcome  # noqa: E402
from stages.common import safe_name  # noqa: E402
from stages.pass2 import union_frames  # noqa: E402
from tables import read_table  # noqa: E402

PER_SPLIT = 100
FAIL_LIMIT = 10          # more than 10 failed frames of 100 in a split: examine the causes
SEED = 43
RATINGS = {"1": "correct", "2": "partly misplaced", "3": "failed"}
SAMPLE_FIELDS = ("order", "dataset", "split", "clip_id", "frame_idx")
RATING_FIELDS = ("dataset", "split", "clip_id", "frame_idx", "rating", "rated_at")
EXIT_REFUSED = 2

# The window
WINDOW = "Landmark check"
MAX_W, MAX_H = 1280, 760          # largest image area, in screen pixels
MIN_W = 1000                      # room for the key help line
HEADER, FOOTER = 52, 30
ZOOM_SIDE = 2.2                   # the face view is this many times the landmarks' box
DOT_COLOR, OUTLINE_COLOR = (0, 230, 0), (0, 200, 255)
POSE_COLOR, POSE_HIDDEN_COLOR = (255, 190, 0), (150, 150, 150)
OUTLINES = (FACE_OVAL, *REGION_POLYGONS["eyes"], *REGION_POLYGONS["mouth"])
# The pose keypoints, in the order of feature_extraction.POSE_NAMES: shoulders, elbows,
# wrists, hips (left, right).
POSE_EDGES = ((0, 1), (0, 2), (2, 4), (1, 3), (3, 5), (0, 6), (1, 7), (6, 7))
KEY_HELP = ("1 correct   2 partly misplaced   3 failed   B back   Z face/whole frame   "
            "H hide overlay   P pose   Q quit")


class Refused(RuntimeError):
    pass


class FrameMismatch(RuntimeError):
    pass


# --------------------------------------------------------------------------------------
# The run folder
# --------------------------------------------------------------------------------------

def check_dir(run_dir):
    return Path(run_dir) / "checks" / "landmark_check"


def read_ledger(run_dir):
    """The run's complete stages, and the select stage's rows, read without writing."""
    path = Path(run_dir) / "state.sqlite"
    if not path.exists():
        raise Refused(f"no run in {run_dir}: start it with run_pipeline.py --until select")
    uri = "file:" + urllib.request.pathname2url(str(path.resolve())) + "?mode=ro"
    db = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        meta = dict(db.execute("SELECT name, value FROM meta").fetchall())
        rows = db.execute("SELECT key, status, info, message FROM units WHERE stage = 'select'").fetchall()
    finally:
        db.close()
    complete = set(json.loads(meta.get("complete_stages", "[]")))
    select = {key: {"key": key, "status": status, "info": json.loads(info) if info else None,
                    "message": message} for key, status, info, message in rows}
    return complete, select


def selected_frames(run_dir, datasets):
    """{(dataset, split): sorted [(clip_id, frame)]}: the frames pass 2 will extract."""
    complete, select = read_ledger(run_dir)
    if "select" not in complete:
        raise Refused("the select stage isn't complete in this run folder. Run "
                      "run_pipeline.py --until select first.")
    out = {}
    for ds in datasets:
        for split in SPLITS:
            prefix = f"{ds}/{split}/"
            pairs = []
            for key, row in select.items():
                if not key.startswith(prefix) or clip_outcome(row) != "ok":
                    continue
                clip_id = key[len(prefix):]
                path = Path(run_dir) / "selections" / ds / split / (safe_name(clip_id) + ".json")
                chosen = json.loads(path.read_text(encoding="utf-8"))["selections"]
                pairs.extend((clip_id, frame) for frame in union_frames(chosen))
            out[(ds, split)] = sorted(pairs)
    return out


def draw(pairs, round_no, dataset, split, exclude=(), n=PER_SPLIT):
    """n of the (clip_id, frame) pairs, not in ``exclude``, at random, in the order drawn."""
    left_out = set(exclude)
    pool = [p for p in sorted(pairs) if p not in left_out]
    rng = np.random.default_rng([SEED, round_no, zlib.crc32(f"{dataset}/{split}".encode("utf-8"))])
    chosen = rng.choice(len(pool), size=min(n, len(pool)), replace=False)
    return [pool[i] for i in chosen]


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    """Written to a temporary file, then renamed, so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".tmp-{path.name}")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def frame_key(row):
    return (row["dataset"], row["split"], row["clip_id"], int(row["frame_idx"]))


def load_or_draw_sample(run_dir, datasets, round_no, exclude_files=(), n=PER_SPLIT):
    """The round's draw: read back if it was already made, else drawn and saved."""
    path = check_dir(run_dir) / f"round{round_no}_sample.csv"
    if path.exists():
        return read_csv(path)
    excluded = set()
    for earlier in range(1, round_no):
        earlier_path = check_dir(run_dir) / f"round{earlier}_sample.csv"
        if earlier_path.exists():
            excluded.update(frame_key(r) for r in read_csv(earlier_path))
    for file in exclude_files:
        excluded.update(frame_key(r) for r in read_csv(file))
    rows = []
    for (ds, split), pairs in selected_frames(run_dir, datasets).items():
        left_out = [(c, f) for d, s, c, f in excluded if (d, s) == (ds, split)]
        for clip_id, frame in draw(pairs, round_no, ds, split, left_out, n):
            rows.append({"order": len(rows) + 1, "dataset": ds, "split": split,
                         "clip_id": clip_id, "frame_idx": int(frame)})
    write_csv(path, SAMPLE_FIELDS, rows)
    return read_csv(path)


def read_ratings(run_dir, round_no):
    path = check_dir(run_dir) / f"round{round_no}_ratings.csv"
    return {frame_key(r): r for r in read_csv(path)} if path.exists() else {}


def save_ratings(run_dir, round_no, sample, ratings):
    rows = [ratings[frame_key(r)] for r in sample if frame_key(r) in ratings]
    write_csv(check_dir(run_dir) / f"round{round_no}_ratings.csv", RATING_FIELDS, rows)


# --------------------------------------------------------------------------------------
# One frame, with its first-pass landmarks
# --------------------------------------------------------------------------------------

def seek_frame(video, index):
    """Stored frame ``index`` by seeking: fast, but some files can't be seeked to an
    exact frame. None if it can't be read."""
    import cv2

    cap = cv2.VideoCapture(str(video))
    try:
        if not cap.isOpened() or not cap.set(cv2.CAP_PROP_POS_FRAMES, index):
            return None
        ok, frame = cap.read()
        return frame if ok else None
    finally:
        cap.release()


def frame_from_start(video, index):
    """Stored frame ``index``, reading the video from the start, as pass 2 reads it."""
    import cv2

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FrameMismatch(f"cannot open {video}")
    try:
        for _ in range(index + 1):
            if not cap.grab():
                raise FrameMismatch(f"{video} ended before frame {index}")
        ok, frame = cap.retrieve()
    finally:
        cap.release()
    if not ok:
        raise FrameMismatch(f"cannot decode frame {index} of {video}")
    return frame


def read_frame(video, index, expected_hash):
    """Stored frame ``index`` of the video, at full resolution, as the pipeline decodes
    it, and checked against the first pass's hash of it. A seek is tried first and kept
    only if the hash matches. Otherwise the video is read from the start."""
    frame = seek_frame(video, index)
    if frame is not None and frame_hash(frame) == expected_hash:
        return frame
    frame = frame_from_start(video, index)
    if frame_hash(frame) != expected_hash:
        raise FrameMismatch(f"frame {index} of {video} isn't the frame the first pass read: "
                            "the video changed since the first pass")
    return frame


def load_item(run_dir, row, videos):
    """The frame of a sample row, its first-pass landmarks and its pose keypoints."""
    ds, split, clip_id, index = frame_key(row)
    path = Path(run_dir) / "pass1" / ds / split / (safe_name(clip_id) + ".npz")
    with np.load(path) as p1:
        scanned, valid = p1["scanned_idx"], p1["valid"]
        where = np.flatnonzero(scanned == index)
        if len(where) != 1 or not valid[where[0]]:
            raise FrameMismatch(f"frame {index} of {clip_id} isn't a valid scanned frame")
        scan = int(where[0])
        landmarks = p1["landmarks"][int(np.cumsum(valid)[scan]) - 1]
        pose = p1["pose"][scan].reshape(-1, 4)
        expected = int(p1["frame_hash"][scan])
    frame = read_frame(videos[(ds, split, clip_id)], index, expected)
    return {"frame": frame, "landmarks": landmarks.astype(np.float64),
            "pose": pose.astype(np.float64), "row": row}


def clip_videos(run_dir, datasets):
    """(dataset, split, clip_id) -> video path, from the run's own clip lists."""
    out = {}
    for ds in datasets:
        for split in SPLITS:
            path = Path(run_dir) / "clips" / f"{ds}_{split}.csv"
            if path.exists():
                table = read_table(path, usecols=["clip_id", "video"])
                out.update({(ds, split, c): v for c, v in zip(table["clip_id"], table["video"])})
    return out


# --------------------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------------------

def view_box(item, zoom):
    """The part of the frame shown: a square around the face, or the whole frame."""
    h, w = item["frame"].shape[:2]
    if not zoom:
        return 0, 0, w, h
    x0, y0, x1, y1 = landmark_box(item["landmarks"], w, h)
    side = min(int(round(ZOOM_SIDE * max(x1 - x0, y1 - y0))), w, h)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    left = int(round(min(max(cx - side / 2, 0), w - side)))
    top = int(round(min(max(cy - side / 2, 0), h - side)))
    return left, top, left + side, top + side


def render(item, zoom=True, overlay=True, pose=False, header=("", "")):
    """The window's picture: a header, the frame with its overlay, and the key help."""
    import cv2

    frame = item["frame"]
    h, w = frame.shape[:2]
    x0, y0, x1, y1 = view_box(item, zoom)
    scale = min(MAX_W / (x1 - x0), MAX_H / (y1 - y0))
    size = (max(1, int(round((x1 - x0) * scale))), max(1, int(round((y1 - y0) * scale))))
    image = cv2.resize(np.ascontiguousarray(frame[y0:y1, x0:x1]), size,
                       interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)

    def to_view(xy):
        return np.round((xy * np.array([w, h]) - np.array([x0, y0])) * scale).astype(np.int32)

    if overlay:
        points = to_view(item["landmarks"])
        for ring in OUTLINES:
            cv2.polylines(image, [points[list(ring)]], True, OUTLINE_COLOR, 1, cv2.LINE_AA)
        radius = 2 if scale >= 2 else 1
        for x, y in points:
            cv2.circle(image, (int(x), int(y)), radius, DOT_COLOR, -1, cv2.LINE_AA)
    keypoints = item.get("pose")
    if pose and keypoints is not None and np.isfinite(keypoints).all():
        points = to_view(keypoints[:, :2])
        seen = keypoints[:, 3] > VISIBILITY_THRESHOLD
        for a, b in POSE_EDGES:
            color = POSE_COLOR if seen[a] and seen[b] else POSE_HIDDEN_COLOR
            cv2.line(image, tuple(map(int, points[a])), tuple(map(int, points[b])), color, 2, cv2.LINE_AA)
        for point, visible in zip(points, seen):
            cv2.circle(image, tuple(map(int, point)), 6, POSE_COLOR if visible else POSE_HIDDEN_COLOR,
                       2, cv2.LINE_AA)
    return frame_canvas(image, header)


def frame_canvas(image, header):
    import cv2

    width = max(image.shape[1], MIN_W)
    canvas = np.full((HEADER + image.shape[0] + FOOTER, width, 3), 32, dtype=np.uint8)
    canvas[HEADER:HEADER + image.shape[0], :image.shape[1]] = image
    for y, text in zip((21, 43), header):
        cv2.putText(canvas, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (240, 240, 240), 1, cv2.LINE_AA)
    cv2.putText(canvas, KEY_HELP, (10, canvas.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (200, 200, 200), 1, cv2.LINE_AA)
    return canvas


def message_canvas(lines):
    """A picture with text only, for the end of the check."""
    return frame_canvas(np.full((200, MIN_W, 3), 32, dtype=np.uint8), (lines + ["", ""])[:2])


# --------------------------------------------------------------------------------------
# Rating
# --------------------------------------------------------------------------------------

def header_lines(sample, ratings, position):
    row = sample[position]
    same_split = [r for r in sample if (r["dataset"], r["split"]) == (row["dataset"], row["split"])]
    in_split = same_split.index(row) + 1
    current = ratings.get(frame_key(row))
    return (f"{row['dataset']} {row['split']}: frame {in_split} of {len(same_split)}   "
            f"({position + 1} of {len(sample)} in all, {len(ratings)} rated)",
            f"clip {row['clip_id']}, frame {row['frame_idx']}   "
            f"rating: {current['rating'] if current else '(not rated yet)'}")


def rate(sample, ratings, save, load, show, next_key, cache_size=4):
    """The rating loop. ``load(row)`` gives a frame with its overlay, ``show(picture)``
    displays it, ``next_key()`` waits for a key (a one-letter string, "back", "quit", or
    None when the window was closed) and ``save(ratings)`` is called after every rating.
    Returns the ratings."""
    position = next((i for i, r in enumerate(sample) if frame_key(r) not in ratings), len(sample))
    view = {"zoom": True, "overlay": True, "pose": False}
    cache = {}
    while True:
        if position >= len(sample):
            show(message_canvas([f"All {len(sample)} frames are rated.",
                                 "Q to finish, or B to go back and change a rating."]))
        else:
            row = sample[position]
            if position not in cache:
                if len(cache) >= cache_size:
                    cache.pop(next(iter(cache)))
                cache[position] = load(row)
            show(render(cache[position], header=header_lines(sample, ratings, position), **view))
        key = next_key()
        if key is None or key == "quit":
            return ratings
        if key == "back":
            position = max(position - 1, 0)
        elif key in RATINGS and position < len(sample):
            row = sample[position]
            ratings[frame_key(row)] = {"dataset": row["dataset"], "split": row["split"],
                                       "clip_id": row["clip_id"], "frame_idx": int(row["frame_idx"]),
                                       "rating": RATINGS[key],
                                       "rated_at": time.strftime("%Y-%m-%d %H:%M:%S")}
            save(ratings)
            position += 1
        elif key == "z":
            view["zoom"] = not view["zoom"]
        elif key == "h":
            view["overlay"] = not view["overlay"]
        elif key == "p":
            view["pose"] = not view["pose"]


def window_keys():
    """Keys from the OpenCV window, as rate() wants them."""
    import cv2

    while True:
        code = cv2.waitKey(100)
        if code == -1:
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return None
            continue
        code &= 0xFF
        if code in (27,) or chr(code).lower() == "q":
            return "quit"
        if code == 8 or chr(code).lower() == "b":
            return "back"
        return chr(code).lower()


def window_show():
    import cv2

    state = {"sized": False}

    def show(picture):
        cv2.imshow(WINDOW, picture)
        if not state["sized"]:
            cv2.resizeWindow(WINDOW, picture.shape[1], picture.shape[0])
            state["sized"] = True
    return show


# --------------------------------------------------------------------------------------
# The result
# --------------------------------------------------------------------------------------

def summarize(sample, ratings, per_split=PER_SPLIT, limit=FAIL_LIMIT):
    """One entry per split: the counts, the failed share with its exact 95% interval,
    and whether more than ``limit`` frames per ``per_split`` failed."""
    from scipy.stats import binomtest

    groups = {}
    for row in sample:
        groups.setdefault((row["dataset"], row["split"]), []).append(row)
    out = []
    for (ds, split), rows in groups.items():
        rated = [ratings[frame_key(r)]["rating"] for r in rows if frame_key(r) in ratings]
        counts = {name: rated.count(name) for name in RATINGS.values()}
        n, failed = len(rated), counts["failed"]
        entry = {"dataset": ds, "split": split, "drawn": len(rows), "rated": n, **counts,
                 "failed_share": failed / n if n else None, "ci95": None,
                 "over_limit": failed * per_split > limit * n if n else False,
                 "complete": n == len(rows)}
        if n:
            ci = binomtest(failed, n).proportion_ci(confidence_level=0.95, method="exact")
            entry["ci95"] = [float(ci.low), float(ci.high)]
        out.append(entry)
    return out


def summary_text(summary, round_no):
    lines = [f"Landmark check, round {round_no}",
             f"{'dataset':<10} {'split':<11} {'rated':>9} {'correct':>8} {'partly':>7} {'failed':>7}"
             f"   failed share (95% CI)"]
    for e in summary:
        share = ("" if e["failed_share"] is None else
                 f"{100 * e['failed_share']:.1f}% ({100 * e['ci95'][0]:.1f}-{100 * e['ci95'][1]:.1f}%)")
        flag = "   over the limit" if e["over_limit"] else ""
        lines.append(f"{e['dataset']:<10} {e['split']:<11} {e['rated']:>4}/{e['drawn']:<4} "
                     f"{e['correct']:>8} {e['partly misplaced']:>7} {e['failed']:>7}   {share}{flag}")
    todo = sum(e["drawn"] - e["rated"] for e in summary)
    over = [f"{e['dataset']} {e['split']}" for e in summary if e["over_limit"]]
    if todo:
        lines.append(f"\nNot finished: {todo} frames still to rate.")
    if over:
        lines.append(f"\nMore than {FAIL_LIMIT} of {PER_SPLIT} frames failed in: {', '.join(over)}.")
        lines.append("Section 4.3: examine the causes, apply one change to every frame of both datasets, "
                     "and repeat the check on 100 new frames per split (--round 2). If the share still "
                     "exceeds 10%, the study goes on and reports the failure rate as a limitation.")
    elif not todo:
        lines.append(f"\nNo split has more than {FAIL_LIMIT} failed frames of {PER_SPLIT}: pass 2 can start.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="for example configs/study.yaml")
    parser.add_argument("--round", type=int, default=1, help="1, or 2 for the repeated check")
    parser.add_argument("--exclude", nargs="*", default=[],
                        help="sample or ratings files of an earlier check in another run folder")
    parser.add_argument("--summary", action="store_true", help="print the result, without the window")
    args = parser.parse_args(argv)
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    run_dir = resolve_path(config["run_dir"], REPO_ROOT)
    datasets = list(config["datasets"])
    try:
        if args.summary:
            path = check_dir(run_dir) / f"round{args.round}_sample.csv"
            if not path.exists():
                raise Refused(f"round {args.round} hasn't started in {run_dir}")
            sample = read_csv(path)
        else:
            sample = load_or_draw_sample(run_dir, datasets, args.round, args.exclude)
    except Refused as error:
        print(f"Can't start: {error}", file=sys.stderr)
        return EXIT_REFUSED
    ratings = read_ratings(run_dir, args.round)

    if not args.summary:
        import cv2

        videos = clip_videos(run_dir, datasets)
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
        try:
            rate(sample, ratings,
                 save=lambda r: save_ratings(run_dir, args.round, sample, r),
                 load=lambda row: load_item(run_dir, row, videos),
                 show=window_show(), next_key=window_keys)
        finally:
            cv2.destroyAllWindows()

    summary = summarize(sample, ratings)
    (check_dir(run_dir) / f"round{args.round}_summary.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(summary_text(summary, args.round))
    return 0


if __name__ == "__main__":
    sys.exit(main())
