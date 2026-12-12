"""Stage 7, training (Section 4.6): every classifier on every condition's features.

Unit: one group (dataset, arm, condition, version, combination), which trains the three
classifiers on the same prepared data. Output: one predictions file per classifier,
``study/predictions/<dataset>/<arm>/<condition>/<classifier>__<combination>/v<i>.csv``,
and at the end ``study/runs.jsonl`` with one line per training run.
"""

import json
from pathlib import Path

import pandas as pd

import selection as sel
from checkpoint import DONE, atomic_write_csv, atomic_write_text
from combine import COMBINATIONS
from dataset import ARMS
from datasets import SPLITS
from stages.common import run_stage_units


def _store(state, directory):
    from dataset import SplitStore

    cache = state["cache"]
    key = ("store", directory)
    if key not in cache:
        cache[key] = SplitStore(directory)
    return cache[key]


def unit(task, state, report):
    from dataset import load_feature_set
    from training import prepare, train_and_predict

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


def run(ctx):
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
    failed = run_stage_units(ctx, "train", "training runs", tasks, "stages.train:unit",
                             init="workers:init_torch", init_args=(ctx.threads,),
                             workers=ctx.train_workers, unit="runs", weight=len(classifiers))
    write_runs_log(ctx)
    if failed:
        raise RuntimeError(f"{failed} training groups failed twice. See --status for the messages, "
                           "then rerun with --retry_failed train")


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
