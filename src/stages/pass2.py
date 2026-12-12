"""Stage 5, second pass (Section 4.3): the selected frames only, at full resolution.

Unit: one clip whose every condition kept a frame. Output: ``pass2/<dataset>/<split>/
<clip>.npz`` for the union of the frames of all conditions and versions. Outcomes:
``ok``, ``hash_mismatch``, ``timeout``, ``error``.

Besides the two feature arms, each frame's 48x48 grayscale face crop is kept for the
convolutional network check (Section 4.6.10), and for test clips the EmotiEffNet
embeddings with one face region grayed out, for Section 4.6.11.
"""

import json
from pathlib import Path

import numpy as np

from checkpoint import atomic_save_npz
from datasets import SPLITS, Clip
from stages.clipsets import selected_clips
from stages.common import run_stage_units, safe_name

BACKEND_INIT = "feature_extraction:make_backend"
OCCLUDED_SPLITS = ("test",)


def union_frames(selections):
    frames = set()
    for value in selections.values():
        for chosen in (value.values() if isinstance(value, dict) else [value]):
            frames.update(int(f) for f in chosen)
    return sorted(frames)


def unit(task, backend, report):  # noqa: ARG001
    clip = Clip(**task["clip"])
    chosen = json.loads(Path(task["selection"]).read_text())["selections"]
    frames = union_frames(chosen)
    with np.load(task["pass1"]) as p1:
        pass1 = {key: p1[key] for key in ("scanned_idx", "valid", "frame_hash", "landmarks")}
    out = backend.second_pass(clip, frames, pass1, occlude=task["occlude"])
    atomic_save_npz(task["out"], **out)
    return {"ok": True, "outputs": [task["rel"]], "info": {
        "status": "ok", "n_frames": len(frames), "face_not_found": int((~out["face_found"]).sum()),
        "mp_seconds": float(out["mp_seconds"].sum()), "learned_seconds": float(out["learned_seconds"].sum()),
        "occluded_seconds": float(out["occluded_seconds"].sum())}}


def run(ctx):
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            for clip in selected_clips(ctx, ds, split):
                name = safe_name(clip.clip_id)
                rel = ctx.rel("pass2", ds, split, name + ".npz")
                tasks[f"{ds}/{split}/{clip.clip_id}"] = {
                    "clip": clip.as_dict(), "occlude": split in OCCLUDED_SPLITS,
                    "selection": str(ctx.path(ctx.rel("selections", ds, split, name + ".json"))),
                    "pass1": str(ctx.path(ctx.rel("pass1", ds, split, name + ".npz"))),
                    "out": str(ctx.path(rel)), "rel": rel}
    run_stage_units(ctx, "pass2", "pass2 clips", tasks, "stages.pass2:unit",
                    init=BACKEND_INIT, init_args=(ctx.config, "pass2"),
                    timeout=ctx.config.get("clip_timeout_seconds"), unit="clips")
