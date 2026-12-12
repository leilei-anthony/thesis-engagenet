"""Stage 6, assembly: one feature matrix per dataset, split and arm, and the clip table.

Unit: one (dataset, split). It keeps the clips that reached the end of the second pass,
the common clips, and records every other clip with its exclusion reason. Outputs, under
``features/<dataset>/<split>/``:

    mediapipe.npy          float32 [n, 1,518]   blendshapes and face landmarks, then pose
    learned.npy            float32 [n, 1,280]   EmotiEffNet embedding
    crops48.npy            uint8   [n, 48, 48]  grayscale face crop (Section 4.6.10)
    learned_occluded.npy   float32 [n, 4, 1,280], test only: the embedding with the eyes,
                           eyebrows, mouth or rest of the face grayed out (Section 4.6.11)
    frame_index.csv        one row per matrix row: clip, video frame, missing flags, timing
    selections.json, clips.csv, exclusions.csv, outcomes.csv, common_clips.txt

Every matrix has the same rows in the same order as ``frame_index.csv``.
"""

import json
from contextlib import ExitStack
from pathlib import Path

import numpy as np
import pandas as pd

import selection as sel
from checkpoint import AtomicNpyWriter, atomic_write_csv, atomic_write_json, atomic_write_text
from datasets import SPLITS
from stages.clipsets import clip_outcome
from stages.common import run_stage_units, safe_name, unit_infos
from stages.pass2 import OCCLUDED_SPLITS

CROP_SIZE = 48


def _clip_rows(task):
    """The clip table, the outcome of each clip in each extraction stage, and the
    common clips: those with outcome ``ok`` in pass 1, select and pass 2."""
    rows, common, outcomes = [], [], []
    for clip in task["clips"]:
        cid = clip["clip_id"]
        status = task["status"][cid]
        reason = None
        for stage in ("pass1", "select", "pass2"):
            s = status.get(stage)
            outcomes.append({"clip_id": cid, "stage": stage, "status": s,
                             "seconds": status.get(f"{stage}_seconds"),
                             "message": status.get(f"{stage}_message")})
            if reason is None and s != "ok":
                reason = s
        if reason is None:
            common.append(cid)
        rows.append({**{k: clip[k] for k in ("clip_id", "participant", "level")},
                     "video_present": clip["video"] is not None, "exclusion": reason,
                     **status.get("counts", {})})
    return pd.DataFrame(rows), sorted(common), outcomes


def unit(task, state, report):  # noqa: ARG001
    from feature_extraction import FACE_DIM, LEARNED_DIM, OCCLUSION_REGIONS, POSE_DIM, RAW_DIM

    out_dir = Path(task["out_dir"])
    pass1_dir, pass2_dir = Path(task["pass1_dir"]), Path(task["pass2_dir"])
    occluded = task["occlude"]
    clips, common, outcomes = _clip_rows(task)

    # First read: the frames of each common clip, to size the matrices.
    selections, n = {}, 0
    for i, cid in enumerate(common):
        name = safe_name(cid)
        selections[cid] = json.loads((Path(task["selections_dir"]) / (name + ".json")).read_text())["selections"]
        with np.load(pass2_dir / (name + ".npz")) as p2:
            n += len(p2["frame_idx"])
        report(i + 1, len(common), "indexing frames")

    # Second read: the rows themselves, one clip at a time.
    index_rows = []
    with ExitStack() as stack:
        mp_array = stack.enter_context(AtomicNpyWriter(out_dir / "mediapipe.npy", (n, RAW_DIM), np.float32))
        learned_array = stack.enter_context(AtomicNpyWriter(out_dir / "learned.npy", (n, LEARNED_DIM), np.float32))
        crops = stack.enter_context(AtomicNpyWriter(out_dir / "crops48.npy", (n, CROP_SIZE, CROP_SIZE), np.uint8))
        occluded_array = None
        if occluded:
            occluded_array = stack.enter_context(AtomicNpyWriter(
                out_dir / "learned_occluded.npy", (n, len(OCCLUSION_REGIONS), LEARNED_DIM), np.float32))
        for i, cid in enumerate(common):
            name = safe_name(cid)
            with np.load(pass2_dir / (name + ".npz")) as p2, np.load(pass1_dir / (name + ".npz")) as p1:
                frames = p2["frame_idx"]
                scan = {int(f): s for s, f in enumerate(p1["scanned_idx"])}
                pose = p1["pose"][[scan[int(f)] for f in frames]]
                if p2["face_features"].shape[1] + POSE_DIM != RAW_DIM:
                    raise ValueError(f"{cid}: {p2['face_features'].shape[1]} face values, expected {FACE_DIM}")
                mp_array.append(np.concatenate([p2["face_features"], pose], axis=1))
                learned_array.append(p2["learned"])
                crops.append(p2["crop48"])
                if occluded_array is not None:
                    occluded_array.append(p2["learned_occluded"])
                for j, f in enumerate(frames):
                    index_rows.append({
                        "clip_id": cid, "frame_idx": int(f), "scan_pos": scan[int(f)],
                        "pose_missing": bool(np.isnan(pose[j]).any()),
                        "face_missing": not bool(p2["face_found"][j]),
                        "mp_seconds": float(p2["mp_seconds"][j]),
                        "learned_seconds": float(p2["learned_seconds"][j])})
            report(i + 1, len(common), "writing features")

    atomic_write_csv(out_dir / "frame_index.csv", pd.DataFrame(
        index_rows, columns=["clip_id", "frame_idx", "scan_pos", "pose_missing", "face_missing",
                             "mp_seconds", "learned_seconds"]))
    atomic_write_json(out_dir / "selections.json", selections)
    atomic_write_csv(out_dir / "clips.csv", clips)
    atomic_write_csv(out_dir / "exclusions.csv",
                     clips[clips["exclusion"].notna()][["clip_id", "participant", "level", "exclusion"]])
    atomic_write_csv(out_dir / "outcomes.csv", pd.DataFrame(outcomes))
    atomic_write_text(out_dir / "common_clips.txt", "".join(c + "\n" for c in common))
    names = ["mediapipe.npy", "learned.npy", "crops48.npy", "frame_index.csv", "selections.json",
             "clips.csv", "common_clips.txt"]
    if occluded:
        names.append("learned_occluded.npy")
    return {"ok": True, "outputs": [f"{task['rel']}/{name}" for name in names], "info": {
        "clips": len(clips), "common": len(common), "frames": n,
        "exclusions": clips["exclusion"].value_counts().to_dict()}}


def _clip_status(key, p1, sl, p2):
    """One clip's outcomes and counts, from the ledger rows of the three extraction
    stages. A later stage is looked at only if the earlier one ended ``ok``."""
    s = {"pass1": clip_outcome(p1.get(key)), "pass1_message": (p1.get(key) or {}).get("message")}
    info = (p1.get(key) or {}).get("info") or {}
    counts = {}
    if info.get("n_scanned"):
        counts = {"n_frames": info["n_frames"], "n_scanned": info["n_scanned"],
                  "n_valid": info["n_valid"],
                  "face_loss_rate": 1 - info["n_face"] / info["n_scanned"],
                  "valid_share": info["n_valid"] / info["n_scanned"],
                  "face_found_but_invalid": info["n_face"] - info["n_valid"],
                  "pass1_seconds": info.get("seconds")}
    s["counts"] = counts
    if s["pass1"] != "ok":
        return s
    s["select"] = clip_outcome(sl.get(key))
    sinfo = (sl.get(key) or {}).get("info") or {}
    for rule in sel.CONTENT_RULES:
        if f"{rule}_candidates" in sinfo:
            counts[f"{rule}_candidates"] = sinfo[f"{rule}_candidates"]
    if s["select"] != "ok":
        return s
    s["pass2"] = clip_outcome(p2.get(key))
    s["pass2_message"] = (p2.get(key) or {}).get("message")
    pinfo = (p2.get(key) or {}).get("info") or {}
    if "n_frames" in pinfo:
        counts["pass2_frames"] = pinfo["n_frames"]
        counts["pass2_seconds_mediapipe"] = pinfo["mp_seconds"]
        counts["pass2_seconds_learned"] = pinfo["learned_seconds"]
        counts["pass2_seconds_occluded"] = pinfo.get("occluded_seconds", 0.0)
    return s


def run(ctx):
    p1, sl, p2 = (unit_infos(ctx.ledger, s) for s in ("pass1", "select", "pass2"))
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            status = {clip.clip_id: _clip_status(f"{ds}/{split}/{clip.clip_id}", p1, sl, p2)
                      for clip in ctx.clips[ds][split]}
            rel = ctx.rel("features", ds, split)
            tasks[f"{ds}/{split}"] = {
                "clips": [c.as_dict() for c in ctx.clips[ds][split]], "status": status,
                "occlude": split in OCCLUDED_SPLITS, "out_dir": str(ctx.path(rel)), "rel": rel,
                "selections_dir": str(ctx.path(ctx.rel("selections", ds, split))),
                "pass1_dir": str(ctx.path(ctx.rel("pass1", ds, split))),
                "pass2_dir": str(ctx.path(ctx.rel("pass2", ds, split)))}
    failed = run_stage_units(ctx, "assemble", "assemble splits", tasks, "stages.assemble:unit",
                             init="workers:init_plain", unit="splits")
    if failed:
        raise RuntimeError("assemble failed. See --status for the message, then rerun with "
                           "--retry_failed assemble")
