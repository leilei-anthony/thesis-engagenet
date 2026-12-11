"""The seven stages of the pipeline and their units of work.

    pass1 -> selectors -> select -> pass2 -> assemble -> train -> analyze

Every stage registers its units in the ledger and runs those not yet done
(``runner.run_units``). A stage is marked complete in the ledger when all its units are
done or have failed twice; a complete stage is never revisited, so later stages always
build on fixed inputs. Everything a run writes is under its ``run_dir``:

    run_dir/state.sqlite, progress.log, design.json
    run_dir/clips/<dataset>_<split>.csv
    run_dir/pass1/<dataset>/<split>/<clip>.npz
    run_dir/selectors/<dataset>/{norm.npz, mil_<split>.npy, mil_<split>_clips.npz}
    run_dir/selectors/<dataset>/v<i>/{fold<j>.pt, fold<j>_scores.npz, scores.npz}
    run_dir/selections/<dataset>/<split>/<clip>.json
    run_dir/pass2/<dataset>/<split>/<clip>.npz
    run_dir/features/<dataset>/<split>/{mediapipe.npy, learned.npy, frame_index.csv,
                                        selections.json, clips.csv, common_clips.txt,
                                        exclusions.csv, outcomes.csv}
    run_dir/study/predictions/<dataset>/<arm>/<condition>/<classifier>__<combination>/v<i>.csv
    run_dir/study/runs.jsonl
    run_dir/analysis/<dataset>/..., run_dir/analysis/generalization/...
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

import selection as sel
from checkpoint import (
    DONE, FAILED, AtomicNpy, atomic_save_npz, atomic_save_torch, atomic_write_csv,
    atomic_write_json, atomic_write_text,
)
from combine import COMBINATIONS
from datasets import SPLITS, Clip
from runner import run_units

STAGES = ("pass1", "selectors", "select", "pass2", "assemble", "train", "analyze")
ARMS = ("mediapipe", "learned")


def safe_name(clip_id):
    return clip_id.replace("/", "_").replace("\\", "_")


class Context:
    """What every stage needs: the config, the run folder, the ledger, the clip lists,
    progress and the stop flag."""

    def __init__(self, config, repo_root, run_dir, ledger, clips, progress=None, stop=None):
        self.config = config
        self.repo_root = Path(repo_root)
        self.run_dir = Path(run_dir)
        self.ledger = ledger
        self.clips = clips                    # {dataset: {split: [Clip]}}
        self.progress = progress
        self.stop = stop
        self.datasets = list(config["datasets"])

    def rel(self, *parts):
        return str(Path(*parts))

    def path(self, rel):
        return self.run_dir / rel

    @property
    def workers(self):
        return int(self.config.get("workers", 0))

    @property
    def train_workers(self):
        return int(self.config.get("train_workers", self.workers))

    @property
    def threads(self):
        return int(self.config.get("threads_per_worker", 1))

    def study(self, name, default):
        value = self.config.get("study", {}).get(name)
        return default if value in (None, "all") else value


# --------------------------------------------------------------------------------------
# Helpers shared by stages
# --------------------------------------------------------------------------------------

def run_stage_units(ctx, stage, label, tasks, fn, init=None, init_args=(), workers=None,
                    timeout=None, unit="units", weight=1, index=None):
    """Runs one group of units with its own progress bar."""
    ctx.ledger.add(stage, list(tasks))
    counts = ctx.ledger.counts(stage)
    if ctx.progress is not None:
        ctx.progress.begin_stage(index or STAGES.index(stage.split(".")[0]) + 1, len(STAGES),
                                 stage, label, counts["total"] * weight, counts[DONE] * weight,
                                 counts[FAILED], unit, weight=weight)
    try:
        return run_units(stage, tasks, fn, ctx.ledger, ctx.progress, ctx.stop,
                         workers=ctx.workers if workers is None else workers, timeout=timeout,
                         init_path=init, init_args=init_args, threads=ctx.threads)
    finally:
        if ctx.progress is not None:
            ctx.progress.end_stage()


def unit_infos(ledger, stage):
    """key -> {"status", "info", "message"} for every unit of a stage."""
    return {row["key"]: row for row in ledger.infos(stage)}


def clip_outcome(row):
    """A clip's outcome in one extraction stage, from its ledger row."""
    if row is None:
        return "not_run"
    if row["status"] == DONE:
        return (row["info"] or {}).get("status", "ok")
    message = row["message"] or ""
    if message == "timeout":
        return "timeout"
    if "HashMismatch" in message or "hash mismatch" in message:
        return "hash_mismatch"
    return "error"


# --------------------------------------------------------------------------------------
# Worker initializers (run once per worker process)
# --------------------------------------------------------------------------------------

def init_backend(config, stage):
    from feature_extraction import make_backend

    return make_backend(config, stage)


def init_torch(threads):
    from training import use_deterministic_torch

    use_deterministic_torch(threads)
    return {"cache": {}}


def init_plain():
    return {"cache": {}}


# --------------------------------------------------------------------------------------
# Stage 1: first pass
# --------------------------------------------------------------------------------------

def pass1_unit(task, backend, report):  # noqa: ARG001
    clip = Clip(**task["clip"])
    if clip.video is None:
        return {"ok": True, "outputs": [], "info": {"status": "missing_video"}}
    out = backend.first_pass(clip)
    atomic_save_npz(task["out"], **out)
    n_valid = int(out["valid"].sum())
    return {"ok": True, "outputs": [task["rel"]], "info": {
        "status": "ok" if n_valid else "no_valid_frame",
        "n_frames": int(out["n_frames"]), "n_scanned": int(len(out["scanned_idx"])),
        "n_face": int(out["face"].sum()), "n_valid": n_valid, "seconds": float(out["seconds"]),
    }}


def stage_pass1(ctx):
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            for clip in ctx.clips[ds][split]:
                rel = ctx.rel("pass1", ds, split, safe_name(clip.clip_id) + ".npz")
                tasks[f"{ds}/{split}/{clip.clip_id}"] = {
                    "clip": clip.as_dict(), "out": str(ctx.path(rel)), "rel": rel}
    run_stage_units(ctx, "pass1", "pass1 clips", tasks, "stages:pass1_unit",
                    init="stages:init_backend", init_args=(ctx.config, "pass1"),
                    timeout=ctx.config.get("clip_timeout_seconds"), unit="clips")


def pass1_status(ctx, ds, split):
    infos = unit_infos(ctx.ledger, "pass1")
    return {clip.clip_id: infos.get(f"{ds}/{split}/{clip.clip_id}") for clip in ctx.clips[ds][split]}


def usable_after_pass1(ctx, ds, split):
    status = pass1_status(ctx, ds, split)
    return [c for c in ctx.clips[ds][split] if clip_outcome(status[c.clip_id]) == "ok"]


# --------------------------------------------------------------------------------------
# Stage 2: learned selectors
# --------------------------------------------------------------------------------------

def selector_norm_unit(task, state, report):  # noqa: ARG001
    from selector_mil import INPUT_DIM, RunningMoments, frame_inputs

    moments = RunningMoments(INPUT_DIM)
    for i, path in enumerate(task["pass1"]):
        with np.load(path) as p1:
            moments.add(frame_inputs(p1))
        report(i + 1, len(task["pass1"]), "reading clips")
    mean, std = moments.result()
    atomic_save_npz(task["out"], mean=mean, std=std)
    return {"ok": True, "outputs": [task["rel"]], "info": {"clips": len(task["pass1"])}}


def selector_data_unit(task, state, report):  # noqa: ARG001
    from selector_mil import INPUT_DIM, frame_inputs, standardize

    with np.load(task["norm"]) as norm:
        mean, std = norm["mean"], norm["std"]
    lengths = [int(n) for n in task["n_valid"]]
    offsets = np.concatenate([[0], np.cumsum(lengths)]).astype(np.int64)
    with AtomicNpy(task["out"], (int(offsets[-1]), INPUT_DIM), np.float16) as matrix:
        for i, path in enumerate(task["pass1"]):
            with np.load(path) as p1:
                x = frame_inputs(p1)
            if len(x) != lengths[i]:
                raise ValueError(f"{path}: {len(x)} valid frames, expected {lengths[i]}")
            matrix[offsets[i]:offsets[i + 1]] = standardize(x, mean, std)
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


def selector_train_unit(task, state, report):  # noqa: ARG001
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


def selector_scores_unit(task, state, report):  # noqa: ARG001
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


def stage_selectors(ctx):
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
            for fold in range(5):
                model_rel = ctx.rel(directory, f"v{version}", f"fold{fold}.pt")
                scores_rel = ctx.rel(directory, f"v{version}", f"fold{fold}_scores.npz")
                train_tasks[f"{ds}/v{version}/fold{fold}"] = {
                    "directory": str(ctx.path(directory)), "seed": sel.version_seed(version),
                    "fold": fold, "model_out": str(ctx.path(model_rel)), "model_rel": model_rel,
                    "scores_out": str(ctx.path(scores_rel)), "scores_rel": scores_rel}
            rel = ctx.rel(directory, f"v{version}", "scores.npz")
            score_tasks[f"{ds}/v{version}"] = {
                "folds": [str(ctx.path(ctx.rel(directory, f"v{version}", f"fold{f}_scores.npz")))
                          for f in range(5)], "out": str(ctx.path(rel)), "rel": rel}
    for stage, label, tasks, fn, init, init_args, unit in (
            ("selectors.norm", "selector input statistics", norm_tasks, "stages:selector_norm_unit",
             None, (), "datasets"),
            ("selectors.data", "selector inputs", data_tasks, "stages:selector_data_unit",
             None, (), "splits"),
            ("selectors.train", "selectors", train_tasks, "stages:selector_train_unit",
             "stages:init_torch", (ctx.threads,), "selectors"),
            ("selectors.scores", "selector scores", score_tasks, "stages:selector_scores_unit",
             None, (), "versions")):
        failed = run_stage_units(ctx, stage, label, tasks, fn, init=init, init_args=init_args,
                                 workers=ctx.train_workers, unit=unit, index=index)
        if failed:
            raise RuntimeError(f"{stage}: {failed} units failed; the learned condition can't be "
                               "built without them. See --status for the messages.")


# --------------------------------------------------------------------------------------
# Stage 3: selection
# --------------------------------------------------------------------------------------

def init_select(run_dir):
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


EMPTY_REASON = {"changepoint": "no_velocity_peak", "bocpd": "no_bocpd_peak", "learned": "no_learned_peak"}


def select_unit(task, state, report):  # noqa: ARG001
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


def stage_select(ctx):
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
    run_stage_units(ctx, "select", "selection clips", tasks, "stages:select_unit",
                    init="stages:init_select", init_args=(str(ctx.run_dir),), unit="clips")


# --------------------------------------------------------------------------------------
# Stage 4: second pass
# --------------------------------------------------------------------------------------

def union_frames(selections):
    frames = set()
    for value in selections.values():
        for chosen in (value.values() if isinstance(value, dict) else [value]):
            frames.update(int(f) for f in chosen)
    return sorted(frames)


def pass2_unit(task, backend, report):  # noqa: ARG001
    clip = Clip(**task["clip"])
    chosen = json.loads(Path(task["selection"]).read_text())["selections"]
    frames = union_frames(chosen)
    with np.load(task["pass1"]) as p1:
        pass1 = {key: p1[key] for key in ("scanned_idx", "valid", "frame_hash", "landmarks")}
    out = backend.second_pass(clip, frames, pass1)
    atomic_save_npz(task["out"], **out)
    return {"ok": True, "outputs": [task["rel"]], "info": {
        "status": "ok", "n_frames": len(frames), "face_not_found": int((~out["face_found"]).sum()),
        "mp_seconds": float(out["mp_seconds"].sum()), "learned_seconds": float(out["learned_seconds"].sum())}}


def selected_clips(ctx, ds, split):
    infos = unit_infos(ctx.ledger, "select")
    return [c for c in usable_after_pass1(ctx, ds, split)
            if clip_outcome(infos.get(f"{ds}/{split}/{c.clip_id}")) == "ok"]


def stage_pass2(ctx):
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            for clip in selected_clips(ctx, ds, split):
                name = safe_name(clip.clip_id)
                rel = ctx.rel("pass2", ds, split, name + ".npz")
                tasks[f"{ds}/{split}/{clip.clip_id}"] = {
                    "clip": clip.as_dict(),
                    "selection": str(ctx.path(ctx.rel("selections", ds, split, name + ".json"))),
                    "pass1": str(ctx.path(ctx.rel("pass1", ds, split, name + ".npz"))),
                    "out": str(ctx.path(rel)), "rel": rel}
    run_stage_units(ctx, "pass2", "pass2 clips", tasks, "stages:pass2_unit",
                    init="stages:init_backend", init_args=(ctx.config, "pass2"),
                    timeout=ctx.config.get("clip_timeout_seconds"), unit="clips")


# --------------------------------------------------------------------------------------
# Stage 5: assemble
# --------------------------------------------------------------------------------------

def assemble_unit(task, state, report):  # noqa: ARG001
    from feature_extraction import FACE_DIM, LEARNED_DIM, POSE_DIM, RAW_DIM

    out_dir = Path(task["out_dir"])
    rows, common, exclusions, outcomes = [], [], [], []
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
    clips = pd.DataFrame(rows)
    common = sorted(common)
    # Frame rows of the common clips.
    frame_rows, selections = [], {}
    loaded = {}
    for i, cid in enumerate(common):
        name = safe_name(cid)
        chosen = json.loads((Path(task["selections_dir"]) / (name + ".json")).read_text())["selections"]
        selections[cid] = chosen
        with np.load(Path(task["pass2_dir"]) / (name + ".npz")) as p2:
            loaded[cid] = {k: p2[k] for k in ("frame_idx", "face_found", "mp_seconds", "learned_seconds")}
        for j, f in enumerate(loaded[cid]["frame_idx"]):
            frame_rows.append((cid, int(f), j))
        report(i + 1, len(common), "indexing frames")
    n = len(frame_rows)
    index_rows = []
    with AtomicNpy(out_dir / "mediapipe.npy", (n, RAW_DIM), np.float32) as mp_array, \
            AtomicNpy(out_dir / "learned.npy", (n, LEARNED_DIM), np.float32) as learned_array:
        row = 0
        for i, cid in enumerate(common):
            name = safe_name(cid)
            with np.load(Path(task["pass2_dir"]) / (name + ".npz")) as p2, \
                    np.load(Path(task["pass1_dir"]) / (name + ".npz")) as p1:
                frames = p2["frame_idx"]
                scan = {int(f): s for s, f in enumerate(p1["scanned_idx"])}
                pose = p1["pose"][[scan[int(f)] for f in frames]]
                m = len(frames)
                mp_array[row:row + m, :FACE_DIM] = p2["face_features"]
                mp_array[row:row + m, FACE_DIM:FACE_DIM + POSE_DIM] = pose
                learned_array[row:row + m] = p2["learned"]
                for j, f in enumerate(frames):
                    index_rows.append({
                        "clip_id": cid, "frame_idx": int(f), "scan_pos": scan[int(f)],
                        "pose_missing": bool(np.isnan(pose[j]).any()),
                        "face_missing": not bool(p2["face_found"][j]),
                        "mp_seconds": float(p2["mp_seconds"][j]),
                        "learned_seconds": float(p2["learned_seconds"][j])})
                row += m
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
    rel = task["rel"]
    outputs = [f"{rel}/{name}" for name in ("mediapipe.npy", "learned.npy", "frame_index.csv",
                                             "selections.json", "clips.csv", "common_clips.txt")]
    return {"ok": True, "outputs": outputs, "info": {
        "clips": len(clips), "common": len(common), "frames": n,
        "exclusions": clips["exclusion"].value_counts().to_dict()}}


def stage_assemble(ctx):
    p1, sl, p2 = (unit_infos(ctx.ledger, s) for s in ("pass1", "select", "pass2"))
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            status = {}
            for clip in ctx.clips[ds][split]:
                key = f"{ds}/{split}/{clip.clip_id}"
                s = {"pass1": clip_outcome(p1.get(key))}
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
                s["pass1_message"] = (p1.get(key) or {}).get("message")
                if s["pass1"] == "ok":
                    s["select"] = clip_outcome(sl.get(key))
                    sinfo = (sl.get(key) or {}).get("info") or {}
                    for rule in sel.CONTENT_RULES:
                        if f"{rule}_candidates" in sinfo:
                            counts[f"{rule}_candidates"] = sinfo[f"{rule}_candidates"]
                    if s["select"] == "ok":
                        s["pass2"] = clip_outcome(p2.get(key))
                        s["pass2_message"] = (p2.get(key) or {}).get("message")
                        pinfo = (p2.get(key) or {}).get("info") or {}
                        if "n_frames" in pinfo:
                            counts["pass2_frames"] = pinfo["n_frames"]
                            counts["pass2_seconds_mediapipe"] = pinfo["mp_seconds"]
                            counts["pass2_seconds_learned"] = pinfo["learned_seconds"]
                status[clip.clip_id] = s
            rel = ctx.rel("features", ds, split)
            tasks[f"{ds}/{split}"] = {
                "clips": [c.as_dict() for c in ctx.clips[ds][split]], "status": status,
                "out_dir": str(ctx.path(rel)), "rel": rel,
                "selections_dir": str(ctx.path(ctx.rel("selections", ds, split))),
                "pass1_dir": str(ctx.path(ctx.rel("pass1", ds, split))),
                "pass2_dir": str(ctx.path(ctx.rel("pass2", ds, split)))}
    failed = run_stage_units(ctx, "assemble", "assemble splits", tasks, "stages:assemble_unit",
                             init="stages:init_plain", unit="splits")
    if failed:
        raise RuntimeError("assemble failed; see --status for the message")


# --------------------------------------------------------------------------------------
# Stage 6: training
# --------------------------------------------------------------------------------------

def _store(state, directory):
    from dataset import SplitStore

    cache = state["cache"]
    key = ("store", directory)
    if key not in cache:
        cache[key] = SplitStore(directory)
    return cache[key]


def train_unit(task, state, report):
    from dataset import load_feature_set
    from training import train_and_predict, prepare

    sets = {}
    for split in SPLITS:
        store = _store(state, task["features"][split])
        sets[split] = load_feature_set(store, split, task["arm"], task["condition"], task["version"])
    seed = sel.version_seed(task["version"])
    data = prepare(sets["train"], sets["validation"], sets["test"], task["combination"], seed)
    outputs, info = [], {"prepare": data["info"], "classifiers": {}}
    for clf in task["classifiers"]:
        result = train_and_predict(clf, data, seed, report=report, threads=task["threads"])
        frames = []
        for split, key in (("validation", "val"), ("test", "test")):
            fs = sets[split]
            frames.append(pd.DataFrame({
                "clip_id": fs.clip_ids, "split": split, "participant": fs.participants,
                "level": fs.level, "y_true": fs.y, "y_pred": result[f"{key}_pred"],
                "score": result[f"{key}_score"]}))
        rel = task["outputs"][clf]
        atomic_write_csv(Path(task["run_dir"]) / rel, pd.concat(frames, ignore_index=True))
        outputs.append(rel)
        info["classifiers"][clf] = result["info"]
    return {"ok": True, "outputs": outputs, "info": info}


def training_design(ctx):
    """The grid of training runs: (dataset, arm, condition, combination, version) groups,
    each training the three classifiers. 2 x 2 x 16 x 4 x 5 = 1,280 groups, 3,840 runs."""
    from training import CLASSIFIERS

    arms = ctx.study("arms", list(ARMS))
    conditions = ctx.study("conditions", [c.id for c in sel.CONDITIONS])
    combinations = ctx.study("combinations", list(COMBINATIONS))
    classifiers = ctx.study("classifiers", list(CLASSIFIERS))
    versions = ctx.study("versions", list(sel.VERSIONS))
    groups = [(ds, arm, cond, comb, v) for ds in ctx.datasets for arm in arms for cond in conditions
              for v in versions for comb in combinations]
    return groups, classifiers


def stage_train(ctx):
    groups, classifiers = training_design(ctx)
    tasks = {}
    for ds, arm, cond, comb, version in groups:
        outputs = {clf: ctx.rel("study", "predictions", ds, arm, cond, f"{clf}__{comb}", f"v{version}.csv")
                   for clf in classifiers}
        tasks[f"{ds}/{arm}/{cond}/v{version}/{comb}"] = {
            "run_dir": str(ctx.run_dir), "arm": arm, "condition": cond, "combination": comb,
            "version": version, "classifiers": classifiers, "outputs": outputs,
            "threads": ctx.threads,
            "features": {s: str(ctx.path(ctx.rel("features", ds, s))) for s in SPLITS}}
    run_stage_units(ctx, "train", "training runs", tasks, "stages:train_unit",
                    init="stages:init_torch", init_args=(ctx.threads,), workers=ctx.train_workers,
                    unit="runs", weight=len(classifiers))
    write_runs_log(ctx)


def write_runs_log(ctx):
    manifest = ctx.ledger.get_meta("manifest", {})
    lines = []
    for row in ctx.ledger.infos("train"):
        if row["status"] != DONE:
            continue
        ds, arm, cond, version, comb = row["key"].split("/")
        for clf, info in (row["info"] or {}).get("classifiers", {}).items():
            lines.append(json.dumps({
                "dataset": ds, "arm": arm, "condition": cond, "classifier": clf, "combination": comb,
                "version": int(version[1:]), "seed": sel.version_seed(int(version[1:])),
                "prepare": row["info"]["prepare"], **info, "group_seconds": row["seconds"],
                "git_commit": manifest.get("code", {}).get("commit"),
                "data": manifest.get("data"), "libraries": manifest.get("libraries")},
                sort_keys=True))
    atomic_write_text(ctx.path("study/runs.jsonl"), "".join(line + "\n" for line in lines))


# --------------------------------------------------------------------------------------
# Stage 7: analysis
# --------------------------------------------------------------------------------------

def analyze_unit(task, state, report):  # noqa: ARG001
    from analysis import analyze_dataset, generalize

    if task["kind"] == "dataset":
        summary = analyze_dataset(task["predictions"], task["features"], task["dataset"], task["out"],
                                  allow_incomplete=task["allow_incomplete"], report=report)
        return {"ok": True, "outputs": [task["rel"] + "/summary.json"], "info": summary}
    generalize(task["analysis"], task["datasets"], task["out"])
    return {"ok": True, "outputs": [task["rel"] + "/generalization_selection.csv"], "info": {}}


def stage_analyze(ctx):
    allow = bool(ctx.config.get("analysis", {}).get("allow_incomplete", False))
    tasks = {}
    for ds in ctx.datasets:
        rel = ctx.rel("analysis", ds)
        tasks[f"{ds}"] = {"kind": "dataset", "dataset": ds, "allow_incomplete": allow,
                          "predictions": str(ctx.path("study/predictions")),
                          "features": str(ctx.path("features")), "out": str(ctx.path(rel)), "rel": rel}
    failed = run_stage_units(ctx, "analyze", "analysis", tasks, "stages:analyze_unit", workers=0,
                             unit="datasets")
    if failed:
        raise RuntimeError("analysis failed; see --status for the message")
    if len(ctx.datasets) == 2:
        rel = ctx.rel("analysis", "generalization")
        run_stage_units(ctx, "analyze.generalization", "generalization", {"both": {
            "kind": "generalization", "analysis": str(ctx.path("analysis")),
            "datasets": ctx.datasets, "out": str(ctx.path(rel)), "rel": rel}},
            "stages:analyze_unit", workers=0, unit="steps", index=STAGES.index("analyze") + 1)


STAGE_FUNCTIONS = {"pass1": stage_pass1, "selectors": stage_selectors, "select": stage_select,
                   "pass2": stage_pass2, "assemble": stage_assemble, "train": stage_train,
                   "analyze": stage_analyze}

# Ledger names of each stage's unit groups, for --status.
LEDGER_STAGES = {"pass1": ["pass1"], "selectors": ["selectors.norm", "selectors.data",
                                                   "selectors.train", "selectors.scores"],
                 "select": ["select"], "pass2": ["pass2"], "assemble": ["assemble"],
                 "train": ["train"], "analyze": ["analyze", "analyze.generalization"]}
