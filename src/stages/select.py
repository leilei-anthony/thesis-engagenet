"""Stage 4, selection (Section 4.4): every condition's frames for every clip.

Unit: one clip with at least one valid frame. Output: ``selections/<dataset>/<split>/
<clip>.json``, as video frame indices. Outcomes: ``ok``, or the first empty condition in
Table 4.1 order: ``no_velocity_peak``, ``no_bocpd_peak``, ``no_learned_peak``.
"""

from pathlib import Path

import numpy as np

import selection as sel
from checkpoint import atomic_write_json
from datasets import SPLITS
from stages.clipsets import usable_after_pass1
from stages.common import run_stage_units, safe_name

EMPTY_REASON = {"changepoint": "no_velocity_peak", "bocpd": "no_bocpd_peak", "learned": "no_learned_peak"}


def init(run_dir):
    return {"run_dir": Path(run_dir), "scores": {}}


def _learned_scores(state, ds, clip_id):
    if ds not in state["scores"]:
        state["scores"].clear()
        per_version = {}
        for version in sel.VERSIONS:
            path = state["run_dir"] / "selectors" / ds / f"v{version}" / "scores.npz"
            with np.load(path) as f:
                ids, offsets, weights = f["clip_ids"].tolist(), f["offsets"], f["weights"]
            per_version[version] = {c: np.array(weights[offsets[i]:offsets[i + 1]]) for i, c in enumerate(ids)}
        state["scores"][ds] = per_version
    return {v: state["scores"][ds][v][clip_id] for v in sel.VERSIONS}


def to_frames(selections, frame_of):
    out = {}
    for cid, value in selections.items():
        if isinstance(value, dict):
            out[cid] = {str(v): [int(frame_of[p]) for p in pos] for v, pos in value.items()}
        else:
            out[cid] = [int(frame_of[p]) for p in value]
    return out


def unit(task, state, report):  # noqa: ARG001
    with np.load(task["pass1"]) as p1:
        valid = p1["valid"]
        scan_pos = np.flatnonzero(valid)
        frame_of = p1["scanned_idx"][valid]
        landmarks = p1["landmarks"]
    learned = _learned_scores(state, task["dataset"], task["clip_id"])
    selections, info = sel.select_clip(task["clip_id"], scan_pos, landmarks, learned)
    status = "ok"
    for condition in sel.CONDITIONS:
        for version in (sel.VERSIONS if condition.versioned else (1,)):
            if len(sel.selection_list(selections, condition.id, version)) == 0:
                status = EMPTY_REASON.get(condition.rule, "no_frames")
                break
        if status != "ok":
            break
    frames = to_frames(selections, frame_of)
    atomic_write_json(task["out"], {"clip_id": task["clip_id"], "selections": frames, "info": info})
    info["status"] = status
    return {"ok": True, "outputs": [task["rel"]], "info": info}


def run(ctx):
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            for clip in usable_after_pass1(ctx, ds, split):
                name = safe_name(clip.clip_id)
                rel = ctx.rel("selections", ds, split, name + ".json")
                tasks[f"{ds}/{split}/{clip.clip_id}"] = {
                    "dataset": ds, "clip_id": clip.clip_id,
                    "pass1": str(ctx.path(ctx.rel("pass1", ds, split, name + ".npz"))),
                    "out": str(ctx.path(rel)), "rel": rel}
    run_stage_units(ctx, "select", "selection clips", tasks, "stages.select:unit",
                    init="stages.select:init", init_args=(str(ctx.run_dir),), unit="clips")
