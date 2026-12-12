"""Tests of the selection rules (Section 4.4) on synthetic signals only."""

import numpy as np
import pytest
from scipy.signal import find_peaks

import selection as S


def old_get_landmark_velocity(landmark_list):
    """The preliminary study's function (feature_extraction.py at prelim-icce2026), as a
    reference for the parity tests."""
    data = np.array(landmark_list, dtype=np.float64)
    if len(data) < 2:
        return np.zeros(len(data))
    data -= np.mean(data, axis=1, keepdims=True)
    diff = np.diff(data, axis=0)
    velocity = np.sqrt(np.sum(diff ** 2, axis=(1, 2)))
    velocity = np.convolve(velocity, np.ones(5) / 5, mode="same")
    return np.pad(velocity, (0, 1), mode="edge")


def fake_landmarks(n, seed=0, jitter=0.002):
    rng = np.random.default_rng(seed)
    base = rng.uniform(0.3, 0.7, size=(1, S.N_LANDMARKS, 2))
    walk = np.cumsum(rng.normal(0, jitter, size=(n, 1, 2)), axis=0)
    return base + walk + rng.normal(0, jitter, size=(n, S.N_LANDMARKS, 2))


# -- conditions ----------------------------------------------------------------------

def test_sixteen_conditions_in_table_order():
    ids = [c.id for c in S.CONDITIONS]
    assert ids == ["sme3", "pos3", "pos5", "pos7", "rand3", "rand5", "rand7", "cp3", "cp5",
                   "cp7", "bocpd3", "bocpd5", "bocpd7", "learned3", "learned5", "learned7"]
    assert [S.version_seed(v) for v in S.VERSIONS] == [42, 43, 44, 45, 46]


# -- position-based rules (spec anchors) ---------------------------------------------

def test_sme_anchor():
    assert S.select_sme(20) == [0, 10, 19]
    assert S.select_sme(3) == [0, 1, 2]
    assert S.select_sme(2) == [0, 1]
    assert S.select_sme(0) == []


@pytest.mark.parametrize("n,k,expected", [
    (20, 3, [3, 10, 16]),
    (20, 5, [2, 6, 10, 14, 18]),
    (20, 7, [1, 4, 7, 10, 12, 15, 18]),
    (150, 3, [25, 75, 125]),
    (150, 5, [15, 45, 75, 105, 135]),
    (150, 7, [10, 32, 53, 75, 96, 117, 139]),
])
def test_positional_anchors(n, k, expected):
    assert S.select_positional(n, k) == expected


def test_positional_boundaries():
    # The first valid frame is taken only when n < 2k, the last only when n <= 2k.
    assert S.select_positional(5, 3)[0] == 0
    assert S.select_positional(6, 3)[0] != 0
    assert S.select_positional(6, 3)[-1] == 5
    assert S.select_positional(7, 3)[-1] != 6


def test_every_rule_keeps_all_frames_when_n_le_k():
    scan = np.array([0, 1])
    lm = fake_landmarks(2)
    sel, _ = S.select_clip("a.mp4", scan, lm, learned_scores={v: np.ones(2) / 2 for v in S.VERSIONS})
    for cid in [c.id for c in S.CONDITIONS]:
        for v in S.VERSIONS:
            assert S.selection_list(sel, cid, v) == [0, 1]
    sel, _ = S.select_clip("a.mp4", np.array([], dtype=int), np.zeros((0, 478, 2)))
    assert sel["cp3"] == [] and sel["rand7"][1] == [] and sel["sme3"] == []


# -- random ---------------------------------------------------------------------------

def test_random_is_reproducible_nested_separated():
    scan = np.arange(150)
    for seed in (42, 43):
        a3 = S.select_random(scan, 3, seed, "clip.mp4")
        a5 = S.select_random(scan, 5, seed, "clip.mp4")
        a7 = S.select_random(scan, 7, seed, "clip.mp4")
        assert a7 == S.select_random(scan, 7, seed, "clip.mp4")
        assert set(a3) <= set(a5) <= set(a7)
        assert a7 == sorted(set(a7))
        assert np.all(np.diff(scan[a7]) >= S.MIN_SEPARATION)
    assert S.select_random(scan, 7, 42, "clip.mp4") != S.select_random(scan, 7, 43, "clip.mp4")
    assert S.select_random(scan, 7, 42, "clip.mp4") != S.select_random(scan, 7, 42, "other.mp4")


def test_random_separation_counts_gaps_and_falls_back():
    # Frames 0-3 and 10-13: positions 0..3 and 10..13 in scanned frames.
    scan = np.array([0, 1, 2, 3, 10, 11, 12, 13])
    picks = S.select_random(scan, 3, 42, "x")
    assert len(picks) == 3
    # At most two frames can be 7 apart here, so the third is taken without separation.
    order = S.random_order(scan, 42, "x")
    kept = [i for i in order[:2]]
    assert abs(scan[kept[0]] - scan[kept[1]]) >= 7


# -- k-Changepoint --------------------------------------------------------------------

@pytest.mark.parametrize("n", [6, 8, 40, 150])
def test_smoothing_matches_preliminary_study(n):
    lm = fake_landmarks(n, seed=n)
    new = S.smooth_velocity(S.landmark_velocity(lm))
    np.testing.assert_allclose(new, old_get_landmark_velocity(lm), rtol=0, atol=1e-12)


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
def test_smoothing_has_one_value_per_frame(n):
    assert len(S.smooth_velocity(S.landmark_velocity(fake_landmarks(n)))) == n


def test_single_run_selection_equals_preliminary_find_peaks():
    for seed in range(20):
        n = 150
        lm = fake_landmarks(n, seed=seed, jitter=0.004)
        scan = np.arange(n) + 3  # offset: positions in scanned frames
        smoothed = old_get_landmark_velocity(lm)
        peaks, _ = find_peaks(smoothed, distance=7)
        for k in S.BUDGETS:
            old = sorted(peaks[np.argsort(smoothed[peaks])[-k:]].tolist())
            sel, _ = S.select_clip("c", scan, lm)
            assert sel[f"cp{k}"] == old


def test_peak_distance_example_from_spec():
    s = np.zeros(40)
    s[5], s[8], s[20], s[30] = 1, 3, 2, 0.5
    scan = np.arange(40)
    cand, h = S.peak_candidates(s, scan)
    assert S.top_peaks(cand, h, scan, 2) == [8, 20]
    assert S.top_peaks(cand, h, scan, 5) == [8, 20, 30]
    cand, h = S.peak_candidates(np.zeros(40), scan)
    assert S.top_peaks(cand, h, scan, 3) == []


def test_velocity_is_not_computed_across_gaps():
    # Two runs; a large jump of the face between them must not create a peak.
    n = 30
    lm = fake_landmarks(n, seed=1)
    lm[15:] += 0.5 * np.random.default_rng(0).normal(size=(1, S.N_LANDMARKS, 2))
    scan = np.concatenate([np.arange(15), np.arange(15) + 40])
    scores = S.changepoint_scores(lm, scan)
    whole = S.smooth_velocity(S.landmark_velocity(lm))
    assert whole[14] > 10 * scores.max()


def test_separation_counts_gap_frames():
    # Peaks at the end of run 1 and the start of run 2: 3 positions apart in V, but 13
    # scanned frames apart, so both survive.
    scan = np.concatenate([np.arange(10), np.arange(10) + 20])
    s = np.zeros(20)
    s[7], s[12] = 2.0, 1.0
    cand, h = S.peak_candidates(s, scan)
    assert S.top_peaks(cand, h, scan, 3) == [7, 12]
    scan_adjacent = np.arange(20)
    cand, h = S.peak_candidates(s, scan_adjacent)
    assert S.top_peaks(cand, h, scan_adjacent, 3) == [7]


# -- k-BOCPD --------------------------------------------------------------------------

def test_bocpd_minimum_run_is_two_lags():
    rng = np.random.default_rng(0)
    for r, expected in [(13, 0), (14, 1), (15, 2)]:
        s = S.bocpd_two_way(rng.normal(size=(r, 3)))
        assert int((s > 0).sum()) == expected
    s = S.bocpd_two_way(rng.normal(size=(14, 3)))
    assert np.flatnonzero(s > 0).tolist() == [7]   # 1-based frame 8 = L + 1


def test_bocpd_matches_the_defended_illustration():
    """Same numbers as _bocpd_two_way in milestones/2026-11-proposal-defense/figures/src/charts.py (1-D)."""
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "milestones/2026-11-proposal-defense/figures/src/charts.py"
    if not path.exists():
        pytest.skip("illustration code not present")
    pytest.importorskip("matplotlib")
    spec = importlib.util.spec_from_file_location("charts", path)
    charts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(charts)
    rng = np.random.default_rng(0)
    for _ in range(5):
        x = rng.normal(0, 0.5, 80)
        x[40:] += 1
        np.testing.assert_allclose(S.bocpd_two_way(x[:, None]), charts._bocpd_two_way(x),
                                   atol=1e-12)


def test_bocpd_detects_a_lasting_shift():
    # Study guide 11.3: a shift of the mean by 1.0 (noise SD 0.5) at frame 50.
    rng = np.random.default_rng(1)
    x = rng.normal(0, 0.5, size=(150, 3))
    x[50:, :] += 1.0
    s = S.bocpd_two_way(x)
    assert abs(int(np.argmax(s)) - 50) <= 1
    assert s.max() > 0.6
    noise = max(S.bocpd_two_way(rng.normal(0, 0.5, size=(150, 3))).max() for _ in range(10))
    assert noise < 0.3


def test_bocpd_prefers_lasting_shift_to_brief_excursion():
    rng = np.random.default_rng(2)
    x = rng.normal(0, 0.3, size=(150, 3))
    x[40:43, 0] += 1.5          # three-frame excursion and back
    x[100:, 0] += 1.5           # lasting shift
    s = S.bocpd_two_way(x)
    assert s[99:102].max() > s[39:42].max()


def test_bocpd_start_bias_removed():
    rng = np.random.default_rng(3)
    counts_two_way = np.zeros(5)
    counts_forward = np.zeros(5)
    scan = np.arange(150)
    for _ in range(300):
        x = rng.normal(size=(150, 3))
        for scores, counts in ((S.bocpd_two_way(x), counts_two_way),
                               (S.bocpd_forward(x, cap=10_000), counts_forward)):
            cand, h = S.peak_candidates(scores, scan)
            for p in S.top_peaks(cand, h, scan, 3):
                counts[min(p * 5 // 150, 4)] += 1
    share_two_way = counts_two_way / counts_two_way.mean()
    share_forward = counts_forward / counts_forward.mean()
    assert share_two_way.max() / share_two_way.min() < 1.45
    assert share_forward[0] > 1.25          # standard BOCPD favors the start


def test_bocpd_enough_candidates_and_nesting():
    rng = np.random.default_rng(4)
    scan = np.arange(150)
    for i in range(50):
        lm = fake_landmarks(150, seed=100 + i, jitter=0.003)
        scores = S.bocpd_scores(lm, scan)
        cand, h = S.peak_candidates(scores, scan)
        kept = S.select_by_distance(scan[cand], h, S.MIN_SEPARATION)
        assert kept.sum() >= 12
        sel, _ = S.select_clip(f"c{i}", scan, lm)
        assert set(sel["bocpd3"]) <= set(sel["bocpd5"]) <= set(sel["bocpd7"])
        assert len(sel["bocpd7"]) == 7
        assert np.all(np.diff(sel["bocpd7"]) >= S.MIN_SEPARATION)
    del rng


def test_bocpd_landmark_shifts_found_through_pca():
    rng = np.random.default_rng(5)
    n = 150
    lm = fake_landmarks(n, seed=6, jitter=0.0005)
    direction = rng.normal(size=(1, S.N_LANDMARKS, 2))
    direction -= direction.mean(axis=1, keepdims=True)
    lm[70:] += 0.01 * direction
    lm[120:] -= 0.012 * direction
    sel, _ = S.select_clip("posture", np.arange(n), lm)
    picks = sel["bocpd3"]
    assert any(abs(p - 70) <= 1 for p in picks)
    assert any(abs(p - 120) <= 1 for p in picks)


def test_bocpd_sign_of_components_does_not_matter():
    rng = np.random.default_rng(7)
    x = rng.normal(size=(60, 3))
    x[30:, 1] += 2
    np.testing.assert_allclose(S.bocpd_two_way(x), S.bocpd_two_way(-x), atol=1e-12)


def test_static_face_gives_no_bocpd_candidates():
    lm = np.repeat(fake_landmarks(1), 40, axis=0)
    assert S.bocpd_scores(lm, np.arange(40)).max() == 0


# -- learned ----------------------------------------------------------------------------

def test_learned_selection_uses_peaks_of_weights():
    scan = np.arange(40)
    w = np.full(40, 0.01)
    w[[5, 9, 20, 33]] = [0.2, 0.3, 0.25, 0.1]
    w /= w.sum()
    assert S.select_from_scores(w, scan, 3) == [9, 20, 33]
    assert S.select_from_scores(w, scan[:3], 3) == [0, 1, 2]
