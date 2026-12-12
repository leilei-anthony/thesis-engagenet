"""Stage 3, learned selectors (Section 4.4, "Learned").

Four groups of units per dataset, run in order: the standardization statistics
(``norm``), the selector inputs of each split (``data``), the 25 cross-fitted selectors
(``train``), and the scores of each version (``scores``). Any failure stops the stage,
since the learned conditions need every selector.
"""

from pathlib import Path

import numpy as np
import pandas as pd

import selection as sel
from checkpoint import AtomicNpyWriter, atomic_save_npz, atomic_save_torch
from datasets import SPLITS
from stages.clipsets import usable_after_pass1
from stages.common import STAGES, run_stage_units, safe_name, unit_infos

N_FOLDS = 5   # selector_mil.N_FOLDS; not imported here, so the main process needn't load torch


def norm_unit(task, state, report):  # noqa: ARG001
    from selector_mil import INPUT_DIM, RunningMoments, frame_inputs

    moments = RunningMoments(INPUT_DIM)
    for i, path in enumerate(task["pass1"]):
        with np.load(path) as p1:
            moments.add(frame_inputs(p1))
        report(i + 1, len(task["pass1"]), "reading clips")
    mean, std = moments.result()
    atomic_save_npz(task["out"], mean=mean, std=std)
    return {"ok": True, "outputs": [task["rel"]], "info": {"clips": len(task["pass1"])}}


def data_unit(task, state, report):  # noqa: ARG001
    from selector_mil import INPUT_DIM, frame_inputs, standardize

    with np.load(task["norm"]) as norm:
        mean, std = norm["mean"], norm["std"]
    lengths = [int(n) for n in task["n_valid"]]
    offsets = np.concatenate([[0], np.cumsum(lengths)]).astype(np.int64)
    with AtomicNpyWriter(task["out"], (int(offsets[-1]), INPUT_DIM), np.float16) as matrix:
        for i, path in enumerate(task["pass1"]):
            with np.load(path) as p1:
                x = frame_inputs(p1)
            if len(x) != lengths[i]:
                raise ValueError(f"{path}: {len(x)} valid frames, expected {lengths[i]}")
            matrix.append(standardize(x, mean, std))
            report(i + 1, len(task["pass1"]), "writing selector inputs")
    atomic_save_npz(task["index_out"], clip_ids=np.array(task["clip_ids"]), offsets=offsets,
                    y=np.array(task["y"], dtype=np.int64),
                    participants=np.array(task["participants"]))
    return {"ok": True, "outputs": [task["rel"], task["index_rel"]], "info": {"frames": int(offsets[-1])}}


def _load_bags(directory, split):
    from selector_mil import Bags

    matrix = np.load(Path(directory) / f"mil_{split}.npy", mmap_mode="r")
    with np.load(Path(directory) / f"mil_{split}_clips.npz") as index:
        clip_ids = index["clip_ids"].tolist()
        offsets, y, participants = index["offsets"], index["y"], index["participants"].tolist()
    return Bags(matrix, offsets, clip_ids), y, participants


def train_unit(task, state, report):  # noqa: ARG001
    from selector_mil import attention_weights, holdout_participants, participant_folds, train_selector

    directory = Path(task["directory"])
    seed, fold = task["seed"], task["fold"]
    bags, y, participants = _load_bags(directory, "train")
    counts = pd.Series(participants).value_counts().to_dict()
    folds = participant_folds(counts, seed)
    own = sorted({p for p in counts if folds[p] != fold})
    held = holdout_participants(own, seed, fold)
    train_idx = [i for i, p in enumerate(participants) if folds[p] != fold and p not in held]
    hold_idx = [i for i, p in enumerate(participants) if p in held]
    scored_idx = [i for i, p in enumerate(participants) if folds[p] == fold]
    model, history = train_selector(bags, y, train_idx, hold_idx, seed, report=report)
    atomic_save_torch(task["model_out"], {"state_dict": model.state_dict(), "history": history,
                                          "seed": seed, "fold": fold})
    clip_ids, weights = [bags.clip_ids[i] for i in scored_idx], attention_weights(model, bags, scored_idx)
    for split in ("validation", "test"):
        other, _, _ = _load_bags(directory, split)
        clip_ids += other.clip_ids
        weights += attention_weights(model, other, list(range(len(other))))
    offsets = np.concatenate([[0], np.cumsum([len(w) for w in weights])]).astype(np.int64)
    flat = np.concatenate(weights) if weights else np.zeros(0)
    atomic_save_npz(task["scores_out"], clip_ids=np.array(clip_ids), offsets=offsets, weights=flat,
                    own_clips=np.array([bags.clip_ids[i] for i in scored_idx]))
    return {"ok": True, "outputs": [task["model_rel"], task["scores_rel"]], "info": {
        "train_clips": len(train_idx), "holdout_clips": len(hold_idx), "scored_train_clips": len(scored_idx),
        "best_epoch": history["best_epoch"], "epochs_run": history["epochs_run"]}}


def _read_scores(path):
    with np.load(path) as f:
        ids, offsets, weights = f["clip_ids"].tolist(), f["offsets"], f["weights"]
        own = set(f["own_clips"].tolist())
    return {c: weights[offsets[i]:offsets[i + 1]] for i, c in enumerate(ids)}, own


def scores_unit(task, state, report):  # noqa: ARG001
    """Training clips: the weights of the selector that did not see them. Validation
    and test clips: the average weights of the five selectors."""
    per_fold = [_read_scores(path) for path in task["folds"]]
    final = {}
    for scores, own in per_fold:
        for clip in own:
            final[clip] = scores[clip]
    others = set(per_fold[0][0]) - set(final)
    for clip in sorted(others):
        final[clip] = np.mean([scores[clip] for scores, _ in per_fold], axis=0)
    ids = sorted(final)
    offsets = np.concatenate([[0], np.cumsum([len(final[c]) for c in ids])]).astype(np.int64)
    atomic_save_npz(task["out"], clip_ids=np.array(ids), offsets=offsets,
                    weights=np.concatenate([final[c] for c in ids]) if ids else np.zeros(0))
    return {"ok": True, "outputs": [task["rel"]], "info": {"clips": len(ids)}}


def run(ctx):
    index = STAGES.index("selectors") + 1
    norm_tasks, data_tasks, train_tasks, score_tasks = {}, {}, {}, {}
    for ds in ctx.datasets:
        directory = ctx.rel("selectors", ds)
        usable = {split: usable_after_pass1(ctx, ds, split) for split in SPLITS}
        infos = unit_infos(ctx.ledger, "pass1")
        p1 = {split: [str(ctx.path(ctx.rel("pass1", ds, split, safe_name(c.clip_id) + ".npz")))
                      for c in usable[split]] for split in SPLITS}
        rel = ctx.rel(directory, "norm.npz")
        norm_tasks[f"{ds}/norm"] = {"pass1": p1["train"], "out": str(ctx.path(rel)), "rel": rel}
        for split in SPLITS:
            rel = ctx.rel(directory, f"mil_{split}.npy")
            index_rel = ctx.rel(directory, f"mil_{split}_clips.npz")
            data_tasks[f"{ds}/{split}"] = {
                "pass1": p1[split], "norm": str(ctx.path(ctx.rel(directory, "norm.npz"))),
                "n_valid": [infos[f"{ds}/{split}/{c.clip_id}"]["info"]["n_valid"] for c in usable[split]],
                "clip_ids": [c.clip_id for c in usable[split]], "y": [c.y for c in usable[split]],
                "participants": [c.participant for c in usable[split]],
                "out": str(ctx.path(rel)), "rel": rel, "index_out": str(ctx.path(index_rel)),
                "index_rel": index_rel}
        for version in sel.VERSIONS:
            for fold in range(N_FOLDS):
                model_rel = ctx.rel(directory, f"v{version}", f"fold{fold}.pt")
                scores_rel = ctx.rel(directory, f"v{version}", f"fold{fold}_scores.npz")
                train_tasks[f"{ds}/v{version}/fold{fold}"] = {
                    "directory": str(ctx.path(directory)), "seed": sel.version_seed(version),
                    "fold": fold, "model_out": str(ctx.path(model_rel)), "model_rel": model_rel,
                    "scores_out": str(ctx.path(scores_rel)), "scores_rel": scores_rel}
            rel = ctx.rel(directory, f"v{version}", "scores.npz")
            score_tasks[f"{ds}/v{version}"] = {
                "folds": [str(ctx.path(ctx.rel(directory, f"v{version}", f"fold{f}_scores.npz")))
                          for f in range(N_FOLDS)], "out": str(ctx.path(rel)), "rel": rel}
    for stage, label, tasks, fn, init, init_args, unit in (
            ("selectors.norm", "selector input statistics", norm_tasks, "stages.selectors:norm_unit",
             None, (), "datasets"),
            ("selectors.data", "selector inputs", data_tasks, "stages.selectors:data_unit",
             None, (), "splits"),
            ("selectors.train", "selectors", train_tasks, "stages.selectors:train_unit",
             "workers:init_torch", (ctx.threads,), "selectors"),
            ("selectors.scores", "selector scores", score_tasks, "stages.selectors:scores_unit",
             None, (), "versions")):
        failed = run_stage_units(ctx, stage, label, tasks, fn, init=init, init_args=init_args,
                                 workers=ctx.train_workers, unit=unit, index=index)
        if failed:
            raise RuntimeError(f"{stage}: {failed} units failed; the learned condition can't be "
                               "built without them. See --status for the messages, fix the cause, "
                               "and run again with --retry_failed selectors.")
