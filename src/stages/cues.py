"""Stage 2, cues (Section 4.6.8): the five visible cues in every valid frame, and their
thresholds, from first-pass outputs only.

The stage runs right after the first pass, so the ledger shows that the thresholds were
fixed before any selector or classifier was trained. Nothing later in the pipeline reads
its outputs: they serve the cue-coincidence report and the check against what a viewer
sees.

Two groups of units:
* ``cues.values``, one per (dataset, split): every cue value of every valid frame, in
  ``cues/<dataset>/<split>_values.npz``.
* ``cues.flags``, one per dataset: the thresholds from the training split, in
  ``cues/<dataset>/thresholds.json``, and which cues each frame shows, in
  ``cues/<dataset>/<split>_flags.npz``.

In both files the frames of each clip are consecutive rows: clip ``i`` holds rows
``offsets[i]:offsets[i + 1]``, in temporal order.
"""

import json
from pathlib import Path

import numpy as np

from checkpoint import atomic_save_npz, atomic_write_json
from datasets import SPLITS
from stages.clipsets import usable_after_pass1
from stages.common import STAGES, run_stage_units, safe_name

FIELDS = ("frame_idx", "scan_pos", "gaze_offset", "head_angle", "eye_opening", "body_displacement",
          "face_loss_onset")


def values_unit(task, state, report):  # noqa: ARG001
    from cues import DEFAULT_FPS, clip_values

    columns = {name: [] for name in FIELDS}
    offsets, fps, fps_missing = [0], [], 0
    for i, (clip_id, path) in enumerate(zip(task["clip_ids"], task["pass1"])):
        with np.load(path) as p1:
            values = clip_values(p1)
            rate = float(p1["fps"])
        if not rate > 0:
            rate, fps_missing = DEFAULT_FPS, fps_missing + 1
        for name in FIELDS:
            columns[name].append(values[name])
        offsets.append(offsets[-1] + len(values["frame_idx"]))
        fps.append(rate)
        report(i + 1, len(task["pass1"]), "reading clips")
    arrays = {name: (np.concatenate(parts) if parts else np.zeros(0)) for name, parts in columns.items()}
    atomic_save_npz(task["out"], clip_ids=np.array(task["clip_ids"], dtype=str),
                    offsets=np.array(offsets, dtype=np.int64), fps=np.array(fps, dtype=np.float64),
                    **arrays)
    return {"ok": True, "outputs": [task["rel"]], "info": {
        "clips": len(task["clip_ids"]), "frames": int(offsets[-1]), "fps_missing": fps_missing}}


def _load(path):
    with np.load(path) as f:
        return {key: f[key] for key in f.files}


def flags_unit(task, state, report):  # noqa: ARG001
    from cues import CUES, VALUES, clip_flags, thresholds

    train = _load(task["values"]["train"])
    limits = thresholds({name: train[name] for name in VALUES})
    atomic_write_json(task["thresholds"], {"thresholds": limits, "training_frames": int(train["offsets"][-1])})
    outputs, shares = [task["rel_thresholds"]], {}
    for i, split in enumerate(SPLITS):
        values = train if split == "train" else _load(task["values"][split])
        offsets = values["offsets"]
        parts = {}
        for c in range(len(values["clip_ids"])):
            rows = slice(int(offsets[c]), int(offsets[c + 1]))
            clip = {name: values[name][rows] for name in FIELDS}
            for name, flags in clip_flags(clip, limits, float(values["fps"][c])).items():
                parts.setdefault(name, []).append(flags)
        flags = {name: (np.concatenate(p) if p else np.zeros(0, dtype=bool)) for name, p in parts.items()}
        atomic_save_npz(task["flags"][split], clip_ids=values["clip_ids"], offsets=offsets,
                        frame_idx=values["frame_idx"], **flags)
        outputs.append(task["rel_flags"][split])
        n = max(int(offsets[-1]), 1)
        shares[split] = {cue: float(flags[cue].sum()) / n for cue in CUES if cue in flags}
        report(i + 1, len(SPLITS), "flagging frames")
    return {"ok": True, "outputs": outputs, "info": {"thresholds": limits, "shares": shares}}


def run(ctx):
    values_tasks, flags_tasks = {}, {}
    for ds in ctx.datasets:
        values = {}
        for split in SPLITS:
            clips = usable_after_pass1(ctx, ds, split)
            rel = ctx.rel("cues", ds, f"{split}_values.npz")
            values[split] = str(ctx.path(rel))
            values_tasks[f"{ds}/{split}"] = {
                "clip_ids": [c.clip_id for c in clips],
                "pass1": [str(ctx.path(ctx.rel("pass1", ds, split, safe_name(c.clip_id) + ".npz")))
                          for c in clips],
                "out": values[split], "rel": rel}
        rel_thr = ctx.rel("cues", ds, "thresholds.json")
        rel_flags = {s: ctx.rel("cues", ds, f"{s}_flags.npz") for s in SPLITS}
        flags_tasks[ds] = {"values": values, "thresholds": str(ctx.path(rel_thr)), "rel_thresholds": rel_thr,
                           "flags": {s: str(ctx.path(r)) for s, r in rel_flags.items()}, "rel_flags": rel_flags}
    index = STAGES.index("cues") + 1
    for stage, label, tasks, fn, workers, unit in (
            ("cues.values", "cue values", values_tasks, "stages.cues:values_unit", None, "splits"),
            ("cues.flags", "cue thresholds", flags_tasks, "stages.cues:flags_unit", 0, "datasets")):
        failed = run_stage_units(ctx, stage, label, tasks, fn, init="workers:init_plain",
                                 workers=workers, unit=unit, index=index)
        if failed:
            raise RuntimeError(f"{stage} failed. See --status for the message, then rerun with "
                               "--retry_failed cues")


def read_thresholds(path):
    return json.loads(Path(path).read_text())["thresholds"]
