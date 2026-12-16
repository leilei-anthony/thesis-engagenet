"""What the classifiers use (manuscript Section 4.6.11): three descriptive analyses of
the trained classifiers, run after the main study from its saved data.

* Feature groups (MediaPipe arm, frames combined by their mean). The values of one group
  are shuffled across the test clips, and the drop in macro F1 is averaged over REPEATS
  shuffles (permutation importance, Breiman 2001).
* Face regions (learned arm, mean). One region of every selected frame is covered with
  gray before EmotiEffNet (done in pass 2), and the change in the predicted probability
  of Highly-Engaged is recorded.
* Frame positions (both arms, concatenation). The values of one frame position are
  shuffled across the test clips.

The best configuration of each dataset gets the analyses that fit its arm and frame
combination. If it uses mean + change, its mean half and its change half are also
shuffled separately ("parts"), which Section 4.6.11 doesn't ask for.

The main run saved predictions, not trained models, so each classifier is trained again
with the same data, seed and thread count. It must reproduce its saved test predictions,
or the unit fails. Nothing of the main run is written to.

Unit: one (dataset, arm, condition, version, combination). Output: one CSV with a row
per classifier and per shuffled or covered item. Only aggregates are written, no clip ids.
"""

import dataclasses
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC

from checkpoint import atomic_write_csv
from dataset import ARM_DIM, SplitStore, load_feature_set
from datasets import SPLITS
from feature_extraction import FEATURE_NAMES, FILL_INDICATORS, OCCLUSION_REGIONS
from selection import CONDITION_BY_ID, selection_list, version_seed
from stats import binary_metrics
from tables import read_table
from training import prepare, train_mlp, train_sklearn

REPEATS = 30             # shuffles per item
SHUFFLE_SEED = 44        # the same shuffles for every configuration of a dataset
SCORE_TOLERANCE = 1e-5   # largest allowed difference from a saved score
LEVELS = (0, 1, 2, 3)


# --------------------------------------------------------------------------------------
# Which columns of a combined vector belong to what
# --------------------------------------------------------------------------------------

def _feature_group(name):
    if name.startswith("AU_eyeLook"):
        return "gaze"                       # 8 blendshapes
    if name.startswith("AU_eyeBlink"):
        return "eye_closure"                # 2 blendshapes
    if name.startswith("AU_"):
        return "other_blendshapes"          # 42 blendshapes
    if name.startswith("FLM_"):
        return "landmarks"                  # 1,434 values
    if name in FILL_INDICATORS:
        return "fill_indicators"            # 2, not among the 1,518 values of the groups
    return "pose"                           # 32 values


FEATURE_GROUPS = ("gaze", "eye_closure", "other_blendshapes", "landmarks", "pose", "fill_indicators")
GROUP_COLUMNS = {g: np.array([i for i, n in enumerate(FEATURE_NAMES) if _feature_group(n) == g])
                 for g in FEATURE_GROUPS}


def shuffled_items(arm, combination, k, analyses):
    """[(analysis, item, part, columns)]: the column sets shuffled, one at a time.
    ``part`` is "all", or the "mean" or "change" half of a mean + change vector."""
    d = ARM_DIM[arm]
    items = []
    if "groups" in analyses:
        if arm != "mediapipe":
            raise ValueError("feature groups exist only in the MediaPipe arm")
        copies = {"concat": k, "mean_change": 2}.get(combination, 1)
        for group, columns in GROUP_COLUMNS.items():
            items.append(("groups", group, "all",
                          np.concatenate([columns + c * d for c in range(copies)])))
            if combination == "mean_change":
                items.append(("groups", group, "mean", columns))
                items.append(("groups", group, "change", columns + d))
        if combination == "mean_selfsim":
            items.append(("groups", "similarities", "all", np.arange(d, d + k * (k - 1) // 2)))
    if "parts" in analyses:
        if combination != "mean_change":
            raise ValueError("only mean + change has two halves")
        items.append(("parts", "whole_half", "mean", np.arange(d)))
        items.append(("parts", "whole_half", "change", np.arange(d, 2 * d)))
    if "positions" in analyses:
        if combination != "concat":
            raise ValueError("only concatenated frames have positions")
        for position in range(k):
            items.append(("positions", f"position_{position + 1}", "all",
                          np.arange(position * d, (position + 1) * d)))
    return items


# --------------------------------------------------------------------------------------
# Trained classifiers
# --------------------------------------------------------------------------------------

def squared_distances(a, b):
    """[len(a), len(b)] squared Euclidean distances."""
    return ((a ** 2).sum(axis=1)[:, None] + (b ** 2).sum(axis=1)[None, :] - 2.0 * (a @ b.T))


class SvmShuffler:
    """Scores of an RBF SVM when some columns of ``x`` are shuffled across its rows.

    The squared distance to a support vector is a sum over columns, so shuffling a set of
    columns only reorders the rows of that set's part of the distances. This gives the
    numbers of ``decision_function`` at a small part of its cost."""

    def __init__(self, model, x):
        self.x = np.asarray(x, dtype=np.float64)
        self.vectors = np.asarray(model.support_vectors_, dtype=np.float64)
        self.weights, self.intercept = model.dual_coef_[0], float(model.intercept_[0])
        self.gamma = float(model._gamma)
        self.total = squared_distances(self.x, self.vectors)

    def _score(self, distances):
        return np.exp(-self.gamma * distances) @ self.weights + self.intercept

    def plain(self):
        return self._score(self.total)

    def shuffle(self, columns, orders):
        """Yields the predicted class of every row, for each row order."""
        part = squared_distances(self.x[:, columns], self.vectors[:, columns])
        rest = self.total - part
        for order in orders:
            yield (self._score(rest + part[order]) > 0).astype(np.int64)


class PlainShuffler:
    """The same for a classifier that is called again on the shuffled rows."""

    def __init__(self, predict, x):
        self.predict, self.x = predict, x

    def shuffle(self, columns, orders):
        original = self.x[:, columns]
        shuffled = self.x.copy()
        for order in orders:
            shuffled[:, columns] = original[order]
            yield self.predict(shuffled)[0]


def train(kind, data, seed, threads, report=None):
    """Trains one classifier as the main study did. Returns (predict, shuffler factory)."""
    if kind == "svm":
        # Same settings as training.train_sklearn, which doesn't return the model itself.
        model = SVC(kernel="rbf", C=1.0, gamma="scale").fit(data["x_train"], data["y_train"])

        def predict(x):
            return model.predict(x).astype(np.int64), model.decision_function(x)

        return predict, lambda x: SvmShuffler(model, x)
    predict, _ = (train_mlp(data, seed, report) if kind == "mlp"
                  else train_sklearn(kind, data, seed, threads))
    return predict, lambda x: PlainShuffler(predict, x)


def probability_map(kind, val_score, val_y):
    """Score -> probability of Highly-Engaged. The MLP and the Random Forest already give
    one. The SVM gives a signed distance, which a logistic curve fitted on the validation
    clips turns into a probability (Platt scaling). It is used only to report changes in
    probability: the SVM's predicted classes stay those of the main study."""
    if kind != "svm":
        return lambda score: np.asarray(score, dtype=np.float64)
    curve = LogisticRegression(C=1e6).fit(np.asarray(val_score)[:, None], val_y)
    return lambda score: curve.predict_proba(np.asarray(score)[:, None])[:, 1]


# --------------------------------------------------------------------------------------
# Measurements
# --------------------------------------------------------------------------------------

def shuffle_orders(n, repeats=REPEATS):
    return [np.random.default_rng([SHUFFLE_SEED, r]).permutation(n) for r in range(repeats)]


def _share_correct(y, pred, level):
    return {lv: float(np.mean(pred[level == lv] == y[level == lv])) if np.any(level == lv) else np.nan
            for lv in LEVELS}


def shuffle_importance(shuffler, items, y, level, plain_pred, repeats=REPEATS, report=None):
    """One row per item: how much macro F1, accuracy and the share of each engagement
    level classified correctly drop when the item's columns are shuffled."""
    base = binary_metrics(y, plain_pred)
    base_level = _share_correct(y, plain_pred, level)
    orders = shuffle_orders(len(y), repeats)
    rows = []
    for number, (analysis, item, part, columns) in enumerate(items, 1):
        f1, accuracy, by_level = [], [], {lv: [] for lv in LEVELS}
        for pred in shuffler.shuffle(columns, orders):
            metrics = binary_metrics(y, pred)
            f1.append(base["macro_f1"] - metrics["macro_f1"])
            accuracy.append(base["accuracy"] - metrics["accuracy"])
            for lv, share in _share_correct(y, pred, level).items():
                by_level[lv].append(base_level[lv] - share)
        rows.append({"analysis": analysis, "item": item, "part": part, "n_columns": len(columns),
                     "macro_f1_plain": base["macro_f1"],
                     "macro_f1_drop": float(np.mean(f1)), "macro_f1_drop_sd_shuffles": float(np.std(f1)),
                     "accuracy_drop": float(np.mean(accuracy)),
                     **{f"correct_drop_level{lv}": float(np.mean(v)) for lv, v in by_level.items()}})
        if report is not None:
            report(number, len(items), "shuffling")
    return rows


def region_changes(predict, to_probability, x_plain, x_covered, y, level):
    """One row per face region: the change in the probability of Highly-Engaged (covered
    minus plain), overall and by engagement level."""
    plain_pred, plain_score = predict(x_plain)
    plain_p = to_probability(plain_score)
    base = binary_metrics(y, plain_pred)["macro_f1"]
    rows = []
    for region, x in zip(OCCLUSION_REGIONS, x_covered):
        pred, score = predict(x)
        change = to_probability(score) - plain_p
        rows.append({"analysis": "regions", "item": region, "part": "all", "macro_f1_plain": base,
                     "macro_f1_drop": base - binary_metrics(y, pred)["macro_f1"],
                     "share_changed_class": float(np.mean(pred != plain_pred)),
                     "p_change": float(change.mean()), "p_change_abs": float(np.abs(change).mean()),
                     **{f"p_change_level{lv}": (float(change[level == lv].mean())
                                                if np.any(level == lv) else np.nan) for lv in LEVELS}})
    return rows


# --------------------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------------------

def with_covered_frames(store, test):
    """The test clips five times over: as they are, then with each face region covered in
    every selected frame. Passed to ``training.prepare`` as one test set, so the covered
    frames are combined and standardized exactly as the plain ones."""
    covered = np.load(store.directory / "learned_occluded.npy", mmap_mode="r")
    blocks = np.zeros((len(OCCLUSION_REGIONS),) + test.frames.shape, dtype=np.float32)
    for i, clip in enumerate(test.clip_ids):
        chosen = selection_list(store.selections[clip], test.condition, test.version)
        rows = [store.row[(clip, int(f))] for f in chosen]
        blocks[:, i, : len(rows)] = covered[rows].transpose(1, 0, 2)
    copies = 1 + len(OCCLUSION_REGIONS)
    return dataclasses.replace(
        test, frames=np.concatenate([test.frames, *blocks]), lengths=np.tile(test.lengths, copies),
        level=np.tile(test.level, copies), clip_ids=test.clip_ids * copies,
        participants=test.participants * copies, missing=np.tile(test.missing, (copies, 1, 1)))


def check_reproduced(path, clip_ids, pred, score):
    """Compares a retrained classifier with its saved test predictions. Returns the
    largest difference between scores, and raises if it isn't the same classifier."""
    saved = read_table(path)
    saved = saved[saved["split"] == "test"]
    if saved["clip_id"].tolist() != list(clip_ids):
        raise RuntimeError(f"{path}: the saved predictions are for other clips")
    largest = float(np.max(np.abs(saved["score"].to_numpy() - score)))
    changed = int(np.sum(saved["y_pred"].to_numpy() != pred))
    if changed or largest > SCORE_TOLERANCE:
        raise RuntimeError(f"{path}: the retrained classifier differs from the main study's: {changed} "
                           f"predicted classes, scores by up to {largest:.2g}")
    return largest


def _store(state, directory):
    key = ("store", directory)
    if key not in state["cache"]:
        state["cache"][key] = SplitStore(directory)
    return state["cache"][key]


def unit(task, state, report):
    stores = {split: _store(state, task["features"][split]) for split in SPLITS}
    arm, condition, version = task["arm"], task["condition"], task["version"]
    sets = {split: load_feature_set(stores[split], split, arm, condition, version) for split in SPLITS}
    test, n = sets["test"], len(sets["test"].clip_ids)
    analyses, k, seed = task["analyses"], CONDITION_BY_ID[condition].k, version_seed(version)
    regions = "regions" in analyses
    data = prepare(sets["train"], sets["validation"],
                   with_covered_frames(stores["test"], test) if regions else test,
                   task["combination"], seed)
    x_test = data["x_test"][:n]
    items = shuffled_items(arm, task["combination"], k, analyses)
    rows, differences = [], {}
    for kind in task["classifiers"]:
        predict, make_shuffler = train(kind, data, seed, task["threads"], report)
        pred, score = predict(x_test)
        differences[kind] = check_reproduced(task["predictions"][kind], test.clip_ids, pred, score)
        found = []
        if items:
            shuffler = make_shuffler(x_test)
            if kind == "svm" and np.max(np.abs(shuffler.plain() - score)) > SCORE_TOLERANCE:
                raise RuntimeError("the fast SVM scores differ from scikit-learn's")
            found += shuffle_importance(shuffler, items, test.y, test.level, pred,
                                        task["repeats"], report)
        if regions:
            to_probability = probability_map(kind, predict(data["x_val"])[1], data["y_val"])
            covered = [data["x_test"][n * (r + 1): n * (r + 2)] for r in range(len(OCCLUSION_REGIONS))]
            found += region_changes(predict, to_probability, x_test, covered, test.y, test.level)
        rows += [{"classifier": kind, **row} for row in found]
    frame = pd.DataFrame(rows)
    for position, (name, value) in enumerate((
            ("dataset", task["dataset"]), ("arm", arm), ("condition", condition),
            ("rule", CONDITION_BY_ID[condition].rule), ("k", k),
            ("combination", task["combination"]), ("version", version), ("n_clips", n))):
        frame.insert(position, name, value)
    atomic_write_csv(Path(task["out_dir"]) / task["output"], frame)
    return {"ok": True, "outputs": [task["output"]], "info": {"largest_score_difference": differences}}


# --------------------------------------------------------------------------------------
# The grid of units, and the tables
# --------------------------------------------------------------------------------------

PHASES = ("best", "mean", "concat")
PHASE_LABELS = {"best": "best configurations", "mean": "feature groups and face regions",
                "concat": "frame positions"}


def parse_configuration(text):
    """'mediapipe/pos7/svm__mean_change' -> (arm, condition, classifier, combination)."""
    arm, condition, rest = text.split("/")
    classifier, combination = rest.split("__")
    return arm, condition, classifier, combination


def build_tasks(run_dir, out_dir, datasets, design, best, threads, repeats=REPEATS):
    """{phase: {key: task}}. ``design`` gives the arms, conditions, combinations,
    classifiers and versions of the main run; ``best`` its best configuration per dataset."""
    run_dir = Path(run_dir)

    def task(ds, arm, condition, version, combination, classifiers, analyses, folder):
        return {"dataset": ds, "arm": arm, "condition": condition, "version": version,
                "combination": combination, "classifiers": list(classifiers), "analyses": analyses,
                "threads": threads, "repeats": repeats, "out_dir": str(out_dir),
                "output": f"units/{folder}/{ds}/{arm}/{condition}/{combination}__v{version}.csv",
                "features": {s: str(run_dir / "features" / ds / s) for s in SPLITS},
                "predictions": {c: str(run_dir / "study" / "predictions" / ds / arm / condition
                                       / f"{c}__{combination}" / f"v{version}.csv") for c in classifiers}}

    tasks = {phase: {} for phase in PHASES}
    for ds in datasets:
        for version in design["versions"]:
            if best[ds]:             # None only in a reduced test run
                arm, condition, classifier, combination = parse_configuration(best[ds])
                analyses = ["groups" if arm == "mediapipe" else "regions"]
                analyses += {"mean_change": ["parts"], "concat": ["positions"]}.get(combination, [])
                tasks["best"][f"{ds}/{arm}/{condition}/v{version}/{combination}"] = task(
                    ds, arm, condition, version, combination, [classifier], analyses, "best")
            for a in design["arms"]:
                for c in design["conditions"]:
                    for phase, wanted in (("mean", ["groups" if a == "mediapipe" else "regions"]),
                                          ("concat", ["positions"])):
                        if phase in design["combinations"]:
                            tasks[phase][f"{ds}/{a}/{c}/v{version}/{phase}"] = task(
                                ds, a, c, version, phase, design["classifiers"], wanted, phase)
    return tasks


TABLES = {"groups": "feature_groups", "regions": "face_regions", "positions": "frame_positions"}
CONFIG_KEYS = ["dataset", "arm", "condition", "rule", "k", "combination", "classifier"]
ITEM_KEYS = ["analysis", "item", "part"]


def over_versions(rows):
    """The mean over the versions of every measure, with the standard deviation over
    versions of the main ones."""
    keys = CONFIG_KEYS + ITEM_KEYS
    measures = [c for c in rows.columns if c not in keys + ["version", "n_clips", "n_columns"]
                and rows[c].notna().any()]
    grouped = rows.groupby(keys, sort=False)
    table = grouped[measures].mean()
    for name in ("macro_f1_drop", "p_change"):
        if name in measures:
            table[f"{name}_sd_versions"] = grouped[name].std()
    table.insert(0, "versions", grouped["version"].nunique())
    return table.reset_index()


def write_tables(out_dir):
    """Rewrites the tables from the units finished so far. Returns {name: rows}."""
    out_dir = Path(out_dir)
    written = {}

    def load(folder):
        files = sorted((out_dir / "units" / folder).rglob("*.csv"))
        return pd.concat([pd.read_csv(f) for f in files], ignore_index=True) if files else None

    def write(name, table):
        atomic_write_csv(out_dir / f"{name}.csv", table)
        written[name] = len(table)

    best = load("best")
    if best is not None:
        write("best_configuration", over_versions(best))
    for folder in ("mean", "concat"):
        rows = load(folder)
        if rows is None:
            continue
        table = over_versions(rows)
        for analysis, name in TABLES.items():
            part = table[table["analysis"] == analysis].dropna(axis=1, how="all")
            if part.empty:
                continue
            write(name, part)
            # One row per rule and budget: the mean over the three classifiers.
            keys = ["dataset", "arm", "rule", "k", "item"]
            numbers = [c for c in part.columns if c not in CONFIG_KEYS + ITEM_KEYS + ["versions"]
                       and "_sd_" not in c]
            write(f"{name}_by_rule", part.groupby(keys, sort=False)[numbers].mean().reset_index())
    return written
