"""Tests of the analyses of what the classifiers use (src/explain.py, Section 4.6.11)."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.svm import SVC

import explain
from dataset import FeatureSet
from feature_extraction import FEATURE_NAMES, LEARNED_DIM, MEDIAPIPE_DIM, OCCLUSION_REGIONS

REPO = Path(__file__).resolve().parents[1]


# -- which columns are shuffled --------------------------------------------------------

def test_feature_groups_cover_every_value_once():
    sizes = {g: len(c) for g, c in explain.GROUP_COLUMNS.items()}
    assert sizes == {"gaze": 8, "eye_closure": 2, "other_blendshapes": 42, "landmarks": 1434,
                     "pose": 32, "fill_indicators": 2}
    assert sorted(np.concatenate(list(explain.GROUP_COLUMNS.values()))) == list(range(MEDIAPIPE_DIM))
    assert [FEATURE_NAMES[i] for i in explain.GROUP_COLUMNS["eye_closure"]] == [
        "AU_eyeBlinkLeft", "AU_eyeBlinkRight"]


def test_items_of_each_combination():
    mean = explain.shuffled_items("mediapipe", "mean", 3, ["groups"])
    assert [i[1] for i in mean] == list(explain.FEATURE_GROUPS)

    change = {(i[1], i[2]): i[3] for i in
              explain.shuffled_items("mediapipe", "mean_change", 3, ["groups", "parts"])}
    d = MEDIAPIPE_DIM
    np.testing.assert_array_equal(change[("gaze", "change")], change[("gaze", "mean")] + d)
    assert set(change[("gaze", "all")]) == set(change[("gaze", "mean")]) | set(change[("gaze", "change")])
    np.testing.assert_array_equal(change[("whole_half", "change")], np.arange(d, 2 * d))

    positions = explain.shuffled_items("learned", "concat", 5, ["positions"])
    np.testing.assert_array_equal(np.concatenate([i[3] for i in positions]), np.arange(5 * LEARNED_DIM))
    concat = explain.shuffled_items("mediapipe", "concat", 3, ["groups"])
    assert len(np.unique(concat[0][3])) == 8 * 3


def test_items_refuse_what_does_not_exist():
    for arguments in (("learned", "mean", 3, ["groups"]), ("learned", "mean", 3, ["positions"]),
                      ("learned", "concat", 3, ["parts"])):
        with pytest.raises(ValueError):
            explain.shuffled_items(*arguments)


# -- shuffling -------------------------------------------------------------------------

def made_up(n=200, d=12, seed=0):
    """Only the first three columns say anything about the class."""
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, d)).astype(np.float32)
    return x, (x[:, :3].sum(axis=1) > 0).astype(np.int64)


def test_fast_svm_equals_scikit_learn_on_shuffled_rows():
    x, y = made_up()
    test, _ = made_up(60, seed=1)
    model = SVC(kernel="rbf", C=1.0, gamma="scale").fit(x, y)
    shuffler = explain.SvmShuffler(model, test)
    np.testing.assert_allclose(shuffler.plain(), model.decision_function(test), atol=1e-9)
    columns, orders = np.array([0, 4, 7]), explain.shuffle_orders(60, 5)
    for order, pred in zip(orders, shuffler.shuffle(columns, orders)):
        moved = test.copy()
        moved[:, columns] = test[order][:, columns]
        np.testing.assert_array_equal(pred, model.predict(moved))
        np.testing.assert_allclose(
            shuffler._score(shuffler.total
                            - explain.squared_distances(shuffler.x[:, columns], shuffler.vectors[:, columns])
                            + explain.squared_distances(shuffler.x[:, columns],
                                                        shuffler.vectors[:, columns])[order]),
            model.decision_function(moved), atol=1e-9)


def test_plain_shuffler_moves_only_its_columns_and_leaves_the_data_alone():
    x, _ = made_up(40)
    before, seen = x.copy(), []
    shuffler = explain.PlainShuffler(lambda v: (seen.append(v.copy()) or np.zeros(len(v)), None), x)
    orders = explain.shuffle_orders(40, 3)
    list(shuffler.shuffle(np.array([1, 2]), orders))
    np.testing.assert_array_equal(x, before)
    for order, got in zip(orders, seen):
        np.testing.assert_array_equal(got[:, [1, 2]], before[order][:, [1, 2]])
        np.testing.assert_array_equal(np.delete(got, [1, 2], axis=1), np.delete(before, [1, 2], axis=1))


@pytest.mark.parametrize("kind", ["mlp", "svm", "rf"])
def test_importance_finds_the_columns_that_matter(kind):
    x, y = made_up(600)
    test, y_test = made_up(300, seed=1)
    level = np.where(y_test == 1, 3, np.arange(300) % 3)
    data = {"x_train": x, "y_train": y, "x_val": test, "y_val": y_test}
    predict, make_shuffler = explain.train(kind, data, 42, 1)
    items = [("groups", "used", "all", np.arange(3)), ("groups", "unused", "all", np.arange(3, 12))]
    used, unused = explain.shuffle_importance(make_shuffler(test), items, y_test, level,
                                              predict(test)[0], repeats=5)
    assert used["macro_f1_drop"] > 0.25
    assert abs(unused["macro_f1_drop"]) < 0.12
    assert all(used[f"correct_drop_level{lv}"] > 0.1 for lv in explain.LEVELS)


# -- face regions ----------------------------------------------------------------------

def test_region_changes_are_covered_minus_plain():
    plain = np.array([[0.9], [0.8], [0.2], [0.1]])
    covered = [plain - 0.1 * r for r in (0, 1, 4, 0)]
    level = np.array([3, 3, 1, 0])
    rows = explain.region_changes(lambda x: ((x[:, 0] >= 0.5).astype(int), x[:, 0]), lambda s: s,
                                  plain, covered, (level == 3).astype(int), level)
    assert [r["item"] for r in rows] == list(OCCLUSION_REGIONS)
    assert [round(r["p_change"], 6) for r in rows] == [0, -0.1, -0.4, 0]
    mouth = rows[2]                       # 0.9 -> 0.5 stays positive, 0.8 -> 0.4 doesn't
    assert mouth["share_changed_class"] == 0.25 and mouth["macro_f1_drop"] > 0
    assert np.isnan(mouth["p_change_level2"])


def test_covered_frames_are_the_selected_ones(tmp_path):
    """Clip b has one frame of three; its other places stay 0."""
    values = np.arange(5 * 4 * LEARNED_DIM, dtype=np.float32).reshape(5, 4, LEARNED_DIM)
    np.save(tmp_path / "learned_occluded.npy", values)

    class Store:
        directory = tmp_path
        selections = {"a": {"rand3": {"1": [0, 1, 2], "2": [1, 2, 3]}}, "b": {"rand3": {"1": [8], "2": [8]}}}
        row = {("a", 0): 0, ("a", 1): 1, ("a", 2): 2, ("a", 3): 3, ("b", 8): 4}

    test = FeatureSet("learned", "rand3", 2, "test", 3, np.ones((2, 3, LEARNED_DIM), np.float32),
                      np.array([3, 1]), np.array([3, 0]), ["a", "b"], ["p", "q"], np.zeros((2, 3, 2), bool))
    out = explain.with_covered_frames(Store, test)
    assert out.frames.shape == (10, 3, LEARNED_DIM) and len(out.clip_ids) == 10
    np.testing.assert_array_equal(out.frames[:2], test.frames)
    for r in range(4):
        np.testing.assert_array_equal(out.frames[2 * (r + 1)], values[1:4, r])
        np.testing.assert_array_equal(out.frames[2 * (r + 1) + 1, 0], values[4, r])
        assert not out.frames[2 * (r + 1) + 1, 1:].any()
    np.testing.assert_array_equal(out.y, np.tile([1, 0], 5))


def test_svm_probabilities_rise_with_the_score():
    rng = np.random.default_rng(0)
    score = rng.normal(size=300)
    y = (score + rng.normal(scale=0.5, size=300) > 0).astype(int)
    p = explain.probability_map("svm", score, y)(np.array([-2.0, 0.0, 2.0]))
    assert p[0] < 0.1 < p[1] < 0.9 < p[2]
    assert explain.probability_map("rf", score, y)([0.3])[0] == 0.3


# -- the check against the main run ----------------------------------------------------

def test_a_different_classifier_is_refused(tmp_path):
    path = tmp_path / "v1.csv"
    pd.DataFrame({"clip_id": ["0", "01", "02"], "split": ["validation", "test", "test"],
                  "y_pred": [0, 1, 0], "score": [0.1, 0.9, 0.2]}).to_csv(path, index=False)
    same = np.array([1, 0]), np.array([0.9, 0.2])
    assert explain.check_reproduced(path, ["01", "02"], *same) < 1e-12
    with pytest.raises(RuntimeError, match="differs"):
        explain.check_reproduced(path, ["01", "02"], np.array([1, 1]), same[1])
    with pytest.raises(RuntimeError, match="differs"):
        explain.check_reproduced(path, ["01", "02"], same[0], np.array([0.9, 0.21]))
    with pytest.raises(RuntimeError, match="other clips"):
        explain.check_reproduced(path, ["02", "01"], *same)


# -- the whole script on a small synthetic run -----------------------------------------

@pytest.mark.slow
def test_script_on_a_finished_run(tmp_path):
    from test_pipeline_e2e import run, write_config

    config = write_config(tmp_path, "main", study={
        "conditions": ["pos3", "rand3"], "combinations": ["mean", "concat", "mean_change"], "versions": [1, 2, 3, 4, 5]})

    def analyze(*extra):
        return subprocess.run([sys.executable, str(REPO / "scripts" / "explain_classifiers.py"), "--config",
                               str(config), "--allow_dirty", "--no_progress", *extra],
                              capture_output=True, text=True, cwd=REPO, timeout=1800)

    early = run(config, "--until", "select")
    assert early.returncode == 0, early.stdout + early.stderr
    assert analyze().returncode == 2                         # the main run isn't finished
    done = run(config)
    assert done.returncode == 0, done.stdout + done.stderr

    def snapshot():
        return {p.relative_to(tmp_path): p.read_bytes() for p in sorted((tmp_path / "main").rglob("*"))
                if p.is_file() and "explain" not in p.parts and not p.name.startswith("state.sqlite")}

    before = snapshot()
    first = analyze("--only", "mean")
    assert first.returncode == 0, first.stdout + first.stderr
    rest = analyze()
    assert rest.returncode == 0, rest.stdout + rest.stderr
    assert snapshot() == before                              # the main run is only read

    out = tmp_path / "main" / "explain"
    groups, regions, positions, best = (pd.read_csv(out / f"{name}.csv") for name in (
        "feature_groups", "face_regions", "frame_positions", "best_configuration"))
    # datasets x conditions x classifiers x items
    assert len(groups) == 2 * 2 * 3 * 6 and set(groups["arm"]) == {"mediapipe"}
    assert len(regions) == 2 * 2 * 3 * 4 and set(regions["arm"]) == {"learned"}
    assert len(positions) == 2 * 2 * 2 * 3 * 3
    assert set(groups["versions"]) == {5} and set(best["dataset"]) == {"engagenet", "daisee"}
    for name in ("feature_groups", "face_regions", "frame_positions"):
        assert "clip_id" not in pd.read_csv(out / f"{name}_by_rule.csv").columns

    # Redoing a unit gives the same numbers.
    tables = {p.name: p.read_bytes() for p in out.glob("*.csv")}
    shutil.rmtree(out / "units" / "mean" / "engagenet" / "learned")
    again = analyze()
    assert again.returncode == 0, again.stdout + again.stderr
    assert {p.name: p.read_bytes() for p in out.glob("*.csv")} == tables
    assert "mean: 40/40 done, 0 failed" in analyze("--status").stdout

    # A main-run prediction that a retrained classifier can't reproduce fails its unit.
    summary = json.loads((tmp_path / "main" / "analysis" / "daisee" / "summary.json").read_text())
    arm, condition, classifier, combination = explain.parse_configuration(summary["best_configuration"])
    path = (tmp_path / "main" / "study" / "predictions" / "daisee" / arm / condition
            / f"{classifier}__{combination}" / "v1.csv")
    frame = pd.read_csv(path, dtype={"clip_id": str, "participant": str})
    frame["score"] += 0.1
    frame.to_csv(path, index=False)
    shutil.rmtree(out / "units" / "best" / "daisee")
    broken = analyze("--only", "best")
    assert broken.returncode == 1 and "differs from the main study" in analyze("--status").stdout
