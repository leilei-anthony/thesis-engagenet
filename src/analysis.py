"""Analysis of one dataset's predictions, and of both datasets together (manuscript
Section 4.6). Only the test predictions enter the comparisons; only the validation
predictions choose the best configuration."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from checkpoint import atomic_write_csv, atomic_write_json
from comparisons import (
    COMBINED_MIN, FAMILY_NAMES, FAMILY_SIZES, REPLICABILITY_ALPHA, REPLICABILITY_MIN,
    SELECTION_FAMILIES, SUBSET_FAMILIES, TABLE_44, VERSIONS, all_configs, combined_outcome,
    generalization, interpret_family4, interpret_family8, outcome, planned_comparisons, symbol,
)
from selection import BUDGETS, CONDITIONS, condition_id, selection_list
from stats import (
    ALPHA, EQUIVALENCE_MARGIN, ParticipantBootstrap, binary_metrics, discordant, durkalski,
    holm, mcnemar_exact, mcnemar_one_sided, replicability_count,
)
from tables import read_table

PREDICTION_COLUMNS = ["clip_id", "split", "participant", "level", "y_true", "y_pred", "score"]


def prediction_path(root, dataset, config, version):
    return (Path(root) / dataset / config.arm / config.condition
            / f"{config.classifier}__{config.combination}" / f"v{version}.csv")


class Predictions:
    def __init__(self, root, dataset):
        self.root, self.dataset = Path(root), dataset
        self._cache = {}

    def get(self, config, version):
        key = (config.id, version)
        if key not in self._cache:
            path = prediction_path(self.root, self.dataset, config, version)
            self._cache[key] = read_table(path) if path.exists() else None
        return self._cache[key]

    def test(self, config, version):
        frame = self.get(config, version)
        return None if frame is None else frame[frame["split"] == "test"].reset_index(drop=True)


# --------------------------------------------------------------------------------------
# Metrics and best configuration
# --------------------------------------------------------------------------------------

def run_metrics(predictions, configs):
    rows = []
    for config in configs:
        for version in VERSIONS:
            frame = predictions.get(config, version)
            if frame is None:
                continue
            for split in ("validation", "test"):
                part = frame[frame["split"] == split]
                metrics = binary_metrics(part["y_true"], part["y_pred"], part["level"])
                rows.append({"config": config.id, "arm": config.arm, "condition": config.condition,
                             "classifier": config.classifier, "combination": config.combination,
                             "version": version, "split": split, "n": len(part), **metrics})
    return pd.DataFrame(rows)


def config_metrics(runs):
    keys = ["config", "arm", "condition", "classifier", "combination", "split"]
    metrics = ["accuracy", "macro_f1", "mcc", "f1_negative", "f1_positive",
               "share_level0_predicted_positive", "share_level1_predicted_positive",
               "share_level2_predicted_positive"]
    grouped = runs.groupby(keys)
    out = grouped[metrics].agg(["mean", "std"])
    out.columns = [f"{m}_{s}" for m, s in out.columns]
    out["n_versions"] = grouped.size()
    return out.reset_index()


def best_configuration(configs_table):
    """Ranks configurations by mean validation macro F1 over the versions; ties by mean
    validation accuracy, then by the order of the design."""
    order = {c.id: i for i, c in enumerate(all_configs())}
    val = configs_table[configs_table["split"] == "validation"].copy()
    val = val[val["n_versions"] == len(VERSIONS)]
    val["design_order"] = val["config"].map(order)
    val = val.sort_values(["macro_f1_mean", "accuracy_mean", "design_order"],
                          ascending=[False, False, True]).reset_index(drop=True)
    val.insert(0, "rank", np.arange(1, len(val) + 1))
    return val


# --------------------------------------------------------------------------------------
# Comparisons
# --------------------------------------------------------------------------------------

def _correct(frame):
    return (frame["y_pred"].to_numpy() == frame["y_true"].to_numpy())


def compare_versions(comparisons, predictions, bootstrap, clip_mask=None, clip_order=None):
    """One row per comparison and version: discordant counts, McNemar and Durkalski
    p-values, accuracy difference with its 95% and 90% intervals. Comparisons with a
    missing version are skipped."""
    rows = []
    for comp in comparisons:
        per_version = []
        for version in VERSIONS:
            a, b = predictions.test(comp.a, version), predictions.test(comp.b, version)
            if a is None or b is None:
                per_version = None
                break
            if not a["clip_id"].equals(b["clip_id"]):
                raise ValueError(f"{comp.id}: the two configurations were tested on different clips")
            if clip_order is not None and a["clip_id"].tolist() != clip_order:
                raise ValueError(f"{comp.id}: predictions are not on the common test clips")
            per_version.append((version, a, b))
        if per_version is None:
            continue
        for version, a, b in per_version:
            ca, cb = _correct(a), _correct(b)
            participants = a["participant"].astype(str).to_numpy()
            if clip_mask is not None:
                keep = clip_mask(a["clip_id"])
                ca, cb, participants_kept = ca[keep], cb[keep], participants[keep]
            else:
                keep, participants_kept = None, participants
            nb, nc = discordant(ca, cb)
            _, p_d = durkalski(ca, cb, participants_kept)
            dist = bootstrap.accuracy_difference(_correct(a), _correct(b),
                                                 mask=None if keep is None else keep.astype(float))
            ci95 = bootstrap.interval(dist, 0.95)
            ci90 = bootstrap.interval(dist, 0.90)
            rows.append({
                "comparison": comp.id, "family": comp.family, "scope": comp.scope, "k": comp.k,
                "a": comp.a.id, "b": comp.b.id, "a_condition": comp.a.condition,
                "b_condition": comp.b.condition, "classifier": comp.a.classifier,
                "a_combination": comp.a.combination, "b_combination": comp.b.combination,
                "a_arm": comp.a.arm, "b_arm": comp.b.arm,
                "version": version, "n_clips": int(len(ca)), "b_only_a": nb, "c_only_b": nc,
                "accuracy_a": 100 * float(ca.mean()), "accuracy_b": 100 * float(cb.mean()),
                "difference": 100 * float(ca.mean() - cb.mean()),
                "ci95_low": ci95[0], "ci95_high": ci95[1], "ci90_low": ci90[0], "ci90_high": ci90[1],
                "p_mcnemar": mcnemar_exact(nb, nc),
                "p_one_sided_a_better": mcnemar_one_sided(nb, nc),
                "p_one_sided_b_better": mcnemar_one_sided(nc, nb),
                "p_durkalski": p_d,
            })
    table = pd.DataFrame(rows)
    if table.empty:
        return table
    for column in ("p_mcnemar", "p_durkalski"):
        table[f"{column}_holm"] = table.groupby(["family", "scope", "version"])[column].transform(
            lambda p: pd.Series(holm(p.to_numpy()), index=p.index))
    table["significant"] = table["p_mcnemar_holm"] < ALPHA
    table["significant_durkalski"] = table["p_durkalski_holm"] < ALPHA
    return table


def comparison_outcomes(versions_table):
    rows = []
    for comp_id, group in versions_table.groupby("comparison", sort=False):
        group = group.sort_values("version")
        label, direction = outcome(group["significant"].tolist(), group["difference"].tolist(),
                                   list(zip(group["ci90_low"], group["ci90_high"])),
                                   EQUIVALENCE_MARGIN)
        label_d, direction_d = outcome(group["significant_durkalski"].tolist(),
                                       group["difference"].tolist(),
                                       list(zip(group["ci90_low"], group["ci90_high"])),
                                       EQUIVALENCE_MARGIN)
        first = group.iloc[0]
        rows.append({
            "comparison": comp_id, "family": int(first["family"]),
            "family_name": FAMILY_NAMES[int(first["family"])], "scope": first["scope"],
            "k": first["k"], "a": first["a"], "b": first["b"], "a_condition": first["a_condition"],
            "b_condition": first["b_condition"], "classifier": first["classifier"],
            "a_combination": first["a_combination"], "b_combination": first["b_combination"],
            "n_clips": int(first["n_clips"]),
            "accuracy_a_mean": group["accuracy_a"].mean(), "accuracy_a_sd": group["accuracy_a"].std(),
            "accuracy_b_mean": group["accuracy_b"].mean(), "accuracy_b_sd": group["accuracy_b"].std(),
            "difference_mean": group["difference"].mean(),
            "versions_significant": int(group["significant"].sum()),
            "versions_significant_durkalski": int(group["significant_durkalski"].sum()),
            "outcome": label, "direction": direction, "symbol": symbol(label, direction),
            "outcome_durkalski": label_d, "symbol_durkalski": symbol(label_d, direction_d),
        })
    return pd.DataFrame(rows)


def combined_outcomes(outcomes):
    rows = []
    selection = outcomes[outcomes["family"].isin(SELECTION_FAMILIES)]
    for (family, a_cond, b_cond), group in selection.groupby(
            ["family", "a_condition", "b_condition"], sort=False):
        cells = list(zip(group["outcome"], group["direction"]))
        complete = len(cells) == 6
        rows.append({
            "family": int(family), "family_name": FAMILY_NAMES[int(family)],
            "a_condition": a_cond, "b_condition": b_cond, "k": group["k"].iloc[0],
            "cells": len(cells),
            "cells_a_better": int(sum(1 for l, d in cells if l.startswith("reliable") and d > 0)),
            "cells_b_better": int(sum(1 for l, d in cells if l.startswith("reliable") and d < 0)),
            "cells_equivalent": int(sum(1 for l, _ in cells if l == "equivalent")),
            "combined": combined_outcome(cells) if complete else "incomplete",
        })
    return pd.DataFrame(rows)


def interpretation_tables(combined):
    lookup = {(r.family, r.a_condition, r.b_condition): r.combined for r in combined.itertuples()}
    t44, t45 = [], []
    for rule in ("changepoint", "bocpd"):
        for k in BUDGETS:
            content = condition_id(rule, k)
            vs_random = lookup.get((2, content, condition_id("random", k)), "incomplete")
            vs_position = lookup.get((1, content, condition_id("positional", k)), "incomplete")
            t44.append({"rule": rule, "k": k, "content_vs_random": vs_random,
                        "content_vs_positional": vs_position,
                        "interpretation": TABLE_44.get((vs_random, vs_position), "incomplete")})
    for k in BUDGETS:
        result = lookup.get((4, condition_id("changepoint", k), condition_id("bocpd", k)), "incomplete")
        name, text = interpret_family4(result)
        t45.append({"family": 4, "k": k, "comparison": f"cp{k} vs bocpd{k}", "combined": result,
                    "outcome": name, "interpretation": text})
        for other in ("changepoint", "bocpd", "random"):
            result = lookup.get((8, condition_id("learned", k), condition_id(other, k)), "incomplete")
            name, text = interpret_family8(result, other)
            t45.append({"family": 8, "k": k, "comparison": f"learned{k} vs {condition_id(other, k)}",
                        "combined": result, "outcome": name, "interpretation": text})
    return pd.DataFrame(t44), pd.DataFrame(t45)


def replicability(versions_table):
    """Family 7: per arm, representation, classifier and version, the count of the 16
    conditions in which the representation is better than the mean, and the reverse."""
    family7 = versions_table[versions_table["family"] == 7]
    rows = []
    for (arm, rep, clf, version), group in family7.groupby(
            ["scope", "a_combination", "classifier", "version"]):
        rows.append({
            "arm": arm, "representation": rep, "classifier": clf, "version": int(version),
            "n_conditions": len(group),
            "k_better": replicability_count(group["p_one_sided_a_better"], REPLICABILITY_ALPHA),
            "k_worse": replicability_count(group["p_one_sided_b_better"], REPLICABILITY_ALPHA),
        })
    counts = pd.DataFrame(rows)
    decisions = []
    if not counts.empty:
        for (arm, rep, clf), group in counts.groupby(["arm", "representation", "classifier"]):
            complete = len(group) == len(VERSIONS) and (group["n_conditions"] == len(CONDITIONS)).all()
            improves = bool(complete and (group["k_better"] >= REPLICABILITY_MIN).all()
                            and (group["k_worse"] == 0).all())
            decisions.append({"arm": arm, "representation": rep, "classifier": clf,
                              "k_better_min": int(group["k_better"].min()),
                              "k_worse_max": int(group["k_worse"].max()),
                              "complete": complete, "improves_on_mean": improves})
    return counts, pd.DataFrame(decisions)


# --------------------------------------------------------------------------------------
# Clips with fewer than k frames
# --------------------------------------------------------------------------------------

def full_budget_clips(store_dir, k):
    """Test clips for which every rule, in every version, kept min(k, n) frames."""
    selections = json.loads((Path(store_dir) / "selections.json").read_text())
    clips = read_table(Path(store_dir) / "clips.csv").set_index("clip_id")
    common = [c for c in (Path(store_dir) / "common_clips.txt").read_text().splitlines() if c]
    keep = set()
    for clip in common:
        n = int(clips.loc[clip, "n_valid"])
        ok = True
        for rule in ("positional", "random", "changepoint", "bocpd", "learned"):
            cid = condition_id(rule, k)
            for version in VERSIONS:
                if len(selection_list(selections[clip], cid, version)) != min(k, n):
                    ok = False
        if ok:
            keep.add(clip)
    return keep, clips


# --------------------------------------------------------------------------------------
# Descriptives
# --------------------------------------------------------------------------------------

def selection_descriptives(store_dir):
    """Frames per clip, positions of the selected frames within the clip (fifths), fill
    rates and second-pass time, per condition, over the common clips of one split."""
    store_dir = Path(store_dir)
    selections = json.loads((store_dir / "selections.json").read_text())
    clips = read_table(store_dir / "clips.csv").set_index("clip_id")
    index = read_table(store_dir / "frame_index.csv")
    row = {(c, int(f)): i for i, (c, f) in enumerate(zip(index["clip_id"], index["frame_idx"]))}
    common = [c for c in (store_dir / "common_clips.txt").read_text().splitlines() if c]
    out = []
    for condition in CONDITIONS:
        versions = VERSIONS if condition.versioned else (1,)
        for version in versions:
            counts, fifths = [], np.zeros(5)
            pose_filled = face_filled = n_frames = 0
            mp_time, learned_time = [], []
            for clip in common:
                frames = selection_list(selections[clip], condition.id, version)
                counts.append(len(frames))
                total = max(int(clips.loc[clip, "n_frames"]), 1)
                for f in frames:
                    fifths[min(int(5 * f / total), 4)] += 1
                rows = [row[(clip, int(f))] for f in frames]
                part = index.iloc[rows]
                pose_filled += int(part["pose_missing"].sum())
                face_filled += int(part["face_missing"].sum())
                n_frames += len(rows)
                mp_time.append(float(part["mp_seconds"].sum()))
                learned_time.append(float(part["learned_seconds"].sum()))
            counts = np.array(counts)
            out.append({
                "condition": condition.id, "version": version if condition.versioned else None,
                "clips": len(common), "frames_mean": counts.mean() if len(counts) else np.nan,
                "frames_min": counts.min() if len(counts) else np.nan,
                "clips_fewer_than_k": int((counts < condition.k).sum()),
                **{f"share_fifth_{i + 1}": fifths[i] / max(fifths.sum(), 1) for i in range(5)},
                "pose_filled_share": pose_filled / max(n_frames, 1),
                "face_filled_share": face_filled / max(n_frames, 1),
                "pass2_seconds_per_clip_mediapipe": float(np.mean(mp_time)) if mp_time else np.nan,
                "pass2_seconds_per_clip_learned": float(np.mean(learned_time)) if learned_time else np.nan,
            })
    table = pd.DataFrame(out)
    table["version"] = table["version"].astype("Int64")
    return table


def clip_descriptives(store_dir):
    clips = read_table(Path(store_dir) / "clips.csv")
    clips["common"] = clips["exclusion"].isna()
    by_level = clips.groupby("level").agg(
        clips=("clip_id", "size"), in_common_set=("common", "sum"),
        face_loss_rate_mean=("face_loss_rate", "mean"),
        valid_share_mean=("valid_share", "mean"))
    exclusions = clips[~clips["common"]].groupby(["exclusion", "level"]).size().unstack(fill_value=0)
    return by_level.reset_index(), exclusions.reset_index()


# --------------------------------------------------------------------------------------
# One dataset
# --------------------------------------------------------------------------------------

def analyze_dataset(predictions_root, features_root, dataset, out_dir, allow_incomplete=False,
                    report=None):
    out_dir = Path(out_dir)
    predictions = Predictions(predictions_root, dataset)
    configs = all_configs()
    missing = [(c.id, v) for c in configs for v in VERSIONS
               if not prediction_path(predictions_root, dataset, c, v).exists()]
    if missing and not allow_incomplete:
        raise RuntimeError(f"{dataset}: {len(missing)} of {len(configs) * len(VERSIONS)} runs "
                           "have no predictions")
    steps = 7
    tick = (lambda i, label: report(i, steps, label)) if report else (lambda i, label: None)

    tick(0, "metrics")
    runs = run_metrics(predictions, configs)
    configs_table = config_metrics(runs)
    best = best_configuration(configs_table)
    atomic_write_csv(out_dir / "metrics_runs.csv", runs)
    atomic_write_csv(out_dir / "metrics_configs.csv", configs_table)
    atomic_write_csv(out_dir / "best_configuration_ranking.csv", best)
    best_test = None
    if len(best):
        top = best.iloc[0]["config"]
        best_test = configs_table[(configs_table["config"] == top) & (configs_table["split"] == "test")]
        atomic_write_csv(out_dir / "best_configuration_test.csv", best_test)

    tick(1, "comparisons")
    test_dir = Path(features_root) / dataset / "test"
    test_clips = read_table(test_dir / "clips.csv").set_index("clip_id")
    common = sorted(c for c in (test_dir / "common_clips.txt").read_text().splitlines() if c)
    bootstrap = ParticipantBootstrap(test_clips.loc[common, "participant"].astype(str).to_numpy())
    comparisons = planned_comparisons()
    versions_table = compare_versions(comparisons, predictions, bootstrap, clip_order=common)
    atomic_write_csv(out_dir / "comparisons_by_version.csv", versions_table)

    tick(2, "outcomes")
    outcomes = comparison_outcomes(versions_table) if len(versions_table) else pd.DataFrame()
    atomic_write_csv(out_dir / "comparisons.csv", outcomes)
    if len(versions_table):
        disagree = versions_table[versions_table["significant"] != versions_table["significant_durkalski"]]
        atomic_write_csv(out_dir / "durkalski_disagreements.csv", disagree)

    tick(3, "combined outcomes")
    combined = combined_outcomes(outcomes) if len(outcomes) else pd.DataFrame(
        columns=["family", "a_condition", "b_condition", "combined"])
    atomic_write_csv(out_dir / "combined_outcomes.csv", combined)
    t44, t45 = interpretation_tables(combined)
    atomic_write_csv(out_dir / "table_4_4_interpretation.csv", t44)
    atomic_write_csv(out_dir / "table_4_5_interpretation.csv", t45)

    tick(4, "replicability")
    counts, decisions = replicability(versions_table) if len(versions_table) else (pd.DataFrame(), pd.DataFrame())
    atomic_write_csv(out_dir / "family7_replicability_counts.csv", counts)
    atomic_write_csv(out_dir / "family7_decisions.csv", decisions)

    tick(5, "full-budget subset")
    subset_rows, subset_sizes = [], []
    for k in BUDGETS:
        keep, _ = full_budget_clips(test_dir, k)
        mask_of = (lambda keep_: (lambda ids: ids.isin(keep_).to_numpy()))(keep)
        chosen = [c for c in comparisons if c.family in SUBSET_FAMILIES and c.k == k]
        table = compare_versions(chosen, predictions, bootstrap, clip_mask=mask_of, clip_order=common)
        if len(table):
            table.insert(0, "subset_k", k)
            subset_rows.append(table)
        kept = test_clips.loc[[c for c in common if c in keep]]
        subset_sizes.append({"k": k, "clips": len(kept),
                             "positive": int((kept["level"] >= 3).sum()),
                             "negative": int((kept["level"] < 3).sum())})
    subset = pd.concat(subset_rows, ignore_index=True) if subset_rows else pd.DataFrame()
    atomic_write_csv(out_dir / "full_budget_subset_by_version.csv", subset)
    atomic_write_csv(out_dir / "full_budget_subset_outcomes.csv",
                     comparison_outcomes(subset) if len(subset) else pd.DataFrame())
    atomic_write_csv(out_dir / "full_budget_subset_sizes.csv", pd.DataFrame(subset_sizes))

    tick(6, "descriptives")
    for split in ("train", "validation", "test"):
        split_dir = Path(features_root) / dataset / split
        atomic_write_csv(out_dir / f"selection_descriptives_{split}.csv", selection_descriptives(split_dir))
        by_level, exclusions = clip_descriptives(split_dir)
        atomic_write_csv(out_dir / f"clips_by_level_{split}.csv", by_level)
        atomic_write_csv(out_dir / f"exclusions_by_level_{split}.csv", exclusions)

    counts_by_family = (versions_table.drop_duplicates("comparison").groupby(["family", "scope"]).size()
                        .to_dict() if len(versions_table) else {})
    summary = {
        "dataset": dataset,
        "runs_found": len(configs) * len(VERSIONS) - len(missing),
        "runs_expected": len(configs) * len(VERSIONS),
        "comparisons_planned": len(comparisons),
        "comparisons_tested": int(versions_table["comparison"].nunique()) if len(versions_table) else 0,
        "family_counts": {f"F{f}/{s}": n for (f, s), n in counts_by_family.items()},
        "family_sizes_expected": FAMILY_SIZES,
        "best_configuration": best.iloc[0]["config"] if len(best) else None,
        "combined_min_cells": COMBINED_MIN,
        "outcomes": outcomes["outcome"].value_counts().to_dict() if len(outcomes) else {},
    }
    atomic_write_json(out_dir / "summary.json", summary)
    tick(steps, "done")
    return summary


def generalize(analysis_root, datasets, out_dir):
    """Section 4.6.7: a result is general if it has the same outcome in both datasets."""
    analysis_root, out_dir = Path(analysis_root), Path(out_dir)
    first, second = datasets

    def read(dataset, name):
        path = analysis_root / dataset / name
        return read_table(path) if path.exists() and path.stat().st_size > 1 else pd.DataFrame()

    combined = [read(d, "combined_outcomes.csv") for d in datasets]
    rows = []
    if all(len(c) for c in combined):
        merged = combined[0].merge(combined[1], on=["family", "a_condition", "b_condition"],
                                   suffixes=(f"_{first}", f"_{second}"))
        for r in merged.itertuples():
            a, b = getattr(r, f"combined_{first}"), getattr(r, f"combined_{second}")
            rows.append({"family": r.family, "a_condition": r.a_condition, "b_condition": r.b_condition,
                         first: a, second: b, "generalization": generalization(a, b)})
    atomic_write_csv(out_dir / "generalization_selection.csv", pd.DataFrame(rows))

    outcomes = [read(d, "comparisons.csv") for d in datasets]
    rows = []
    if all(len(o) for o in outcomes):
        merged = outcomes[0].merge(outcomes[1], on=["comparison"], suffixes=(f"_{first}", f"_{second}"))
        for r in merged.itertuples():
            a, b = getattr(r, f"symbol_{first}"), getattr(r, f"symbol_{second}")
            rows.append({"comparison": r.comparison, "family": getattr(r, f"family_{first}"),
                         first: a, second: b, "generalization": generalization(a, b)})
    atomic_write_csv(out_dir / "generalization_comparisons.csv", pd.DataFrame(rows))

    decisions = [read(d, "family7_decisions.csv") for d in datasets]
    rows = []
    if all(len(d) for d in decisions):
        merged = decisions[0].merge(decisions[1], on=["arm", "representation", "classifier"],
                                    suffixes=(f"_{first}", f"_{second}"))
        for r in merged.itertuples():
            a, b = getattr(r, f"improves_on_mean_{first}"), getattr(r, f"improves_on_mean_{second}")
            rows.append({"arm": r.arm, "representation": r.representation, "classifier": r.classifier,
                         first: bool(a), second: bool(b),
                         "generalization": "general" if a and b else
                         ("not replicated" if a or b else "no improvement in either")})
    atomic_write_csv(out_dir / "generalization_family7.csv", pd.DataFrame(rows))
    return True

