"""Tests of the frame combinations, the training-mean fill and the classifiers."""

import numpy as np
import pytest

from combine import COMBINATIONS, FrameScaler, combine, combined_dim
from dataset import FeatureSet, fill_missing
from feature_extraction import FEATURE_NAMES, MEDIAPIPE_DIM, RAW_DIM
from training import prepare, smote, train_and_predict


def frames(*rows, k=3):
    x = np.zeros((1, k, len(rows[0])))
    x[0, : len(rows)] = rows
    return x, np.array([len(rows)])


# -- combinations: the worked examples of the spec ------------------------------------

@pytest.mark.parametrize("rows,mean,concat,change,sims", [
    ([(1, 0), (0, 1), (1, 0)], (2 / 3, 1 / 3), (1, 0, 0, 1, 1, 0), (1, 1), [0, 1, 0]),
    ([(1, 0), (1, 0), (0, 1)], (2 / 3, 1 / 3), (1, 0, 1, 0, 0, 1), (0.5, 0.5), [1, 0, 0]),
])
def test_combination_examples(rows, mean, concat, change, sims):
    x, n = frames(*rows)
    scaler = FrameScaler.identity(2)
    np.testing.assert_allclose(combine(x, n, "mean", scaler)[0], mean)
    np.testing.assert_allclose(combine(x, n, "concat", scaler)[0], concat)
    np.testing.assert_allclose(combine(x, n, "mean_change", scaler)[0], list(mean) + list(change))
    np.testing.assert_allclose(combine(x, n, "mean_selfsim", scaler)[0], list(mean) + sims, atol=1e-9)


def test_missing_frames_give_zeros():
    x, n = frames((1, 2), (3, 4), k=5)
    scaler = FrameScaler.identity(2)
    concat = combine(x, n, "concat", scaler)[0]
    assert np.all(concat[4:] == 0)
    sims = combine(x, n, "mean_selfsim", scaler)[0][2:]
    assert len(sims) == 10 and np.count_nonzero(sims) == 1


def test_one_frame_has_no_change():
    x, n = frames((1, 2))
    assert np.all(combine(x, n, "mean_change", FrameScaler.identity(2))[0][2:] == 0)


def test_values_past_length_never_matter():
    x, n = frames((1, 2), (3, 4))
    y = x.copy()
    y[0, 2] = 999
    scaler = FrameScaler.identity(2)
    for method in COMBINATIONS:
        np.testing.assert_array_equal(combine(x, n, method, scaler), combine(y, n, method, scaler))


@pytest.mark.parametrize("k,selfsim", [(3, 1523), (5, 1530), (7, 1541)])
def test_combined_dims(k, selfsim):
    assert combined_dim("mean", 1520, k) == 1520
    assert combined_dim("concat", 1520, k) == 1520 * k
    assert combined_dim("mean_change", 1520, k) == 3040
    assert combined_dim("mean_selfsim", 1520, k) == selfsim


def test_scaler_ignores_padding():
    x = np.array([[[1.0], [3.0], [100.0]], [[5.0], [0.0], [0.0]]])
    scaler = FrameScaler().fit(x, np.array([2, 1]))
    np.testing.assert_allclose(scaler.mean, [3.0])


# -- feature names and the training-mean fill ----------------------------------------

def test_feature_names():
    assert len(FEATURE_NAMES) == MEDIAPIPE_DIM == 1520
    assert FEATURE_NAMES[-2:] == ("pose_filled", "face_filled")
    assert RAW_DIM == 1518


def _fs(frames_, lengths, missing, split="train", level=None):
    n, k, _ = frames_.shape
    return FeatureSet("mediapipe", "cp3", 1, split, k, frames_.astype(np.float32),
                      np.array(lengths), np.array(level if level is not None else [3] * n),
                      [f"c{i}" for i in range(n)], [f"p{i}" for i in range(n)], missing)


def test_fill_uses_training_mean_and_indicators():
    k = 2
    train = np.zeros((2, k, RAW_DIM))
    train[0, 0, :] = 1.0
    train[0, 1, :] = 3.0
    train[1, 0, :] = np.nan          # both face and pose missing
    train[1, 1, :] = 99.0            # padding (length 1)
    missing = np.zeros((2, k, 2), dtype=bool)
    missing[1, 0] = True
    test = np.full((1, k, RAW_DIM), np.nan)
    test_missing = np.ones((1, k, 2), dtype=bool)
    tr, te = fill_missing(_fs(train, [2, 1], missing), _fs(test, [1], test_missing, "test"))
    assert tr.frames.shape[2] == MEDIAPIPE_DIM
    np.testing.assert_allclose(tr.frames[1, 0, :RAW_DIM], 2.0)    # mean of 1 and 3
    np.testing.assert_allclose(te.frames[0, 0, :RAW_DIM], 2.0)
    assert list(tr.frames[1, 0, RAW_DIM:]) == [1.0, 1.0]
    assert np.all(te.frames[0, 1] == 0)                             # padding stays 0


# -- training ----------------------------------------------------------------------------

def _toy_sets(seed=0, n=60, k=3, d=8):
    rng = np.random.default_rng(seed)
    out = []
    for split, m in (("train", n), ("validation", 20), ("test", 20)):
        level = rng.choice([0, 1, 2, 3], size=m, p=[0.2, 0.2, 0.2, 0.4])
        x = rng.normal(size=(m, k, d)) + (level >= 3)[:, None, None] * 0.8
        out.append(FeatureSet("learned", "pos3", 1, split, k, x.astype(np.float32),
                              rng.integers(1, k + 1, size=m), level,
                              [f"{split}{i}" for i in range(m)], [f"p{i % 5}" for i in range(m)],
                              np.zeros((m, k, 2), dtype=bool)))
    return out


def test_smote_balances_and_keeps_real_rows():
    x = np.random.default_rng(0).normal(size=(30, 4))
    y = np.array([0] * 20 + [1] * 10)
    xr, yr, info = smote(x, y, 42)
    assert np.bincount(yr).tolist() == [20, 20]
    np.testing.assert_array_equal(xr[:30], x)
    xr2, _, _ = smote(x, y, 42)
    np.testing.assert_array_equal(xr, xr2)
    assert info["n_synthetic"] == 10


@pytest.mark.parametrize("clf", ["mlp", "svm", "rf"])
def test_training_is_deterministic_and_learns(clf):
    train, val, test = _toy_sets()
    data = prepare(train, val, test, "mean", 42)
    a = train_and_predict(clf, data, 42)
    b = train_and_predict(clf, prepare(train, val, test, "mean", 42), 42)
    np.testing.assert_array_equal(a["test_pred"], b["test_pred"])
    np.testing.assert_allclose(a["test_score"], b["test_score"])
    assert np.mean(a["test_pred"] == test.y) > 0.6


def test_test_labels_never_reach_training():
    train, val, test = _toy_sets()
    data = prepare(train, val, test, "concat", 42)
    assert "y_test" not in data
    test.level[:] = 0
    data2 = prepare(train, val, test, "concat", 42)
    np.testing.assert_array_equal(data["x_test"], data2["x_test"])
