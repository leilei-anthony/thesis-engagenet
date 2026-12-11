"""Tests of the statistics and the planned comparisons (Section 4.6)."""

import numpy as np
import pytest

import comparisons as C
from stats import (
    ParticipantBootstrap, binary_metrics, durkalski, holm, mcnemar_exact, mcnemar_one_sided,
    replicability_count,
)


def test_mcnemar_anchor():
    assert mcnemar_exact(60, 40) == pytest.approx(0.0569, abs=5e-5)
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_one_sided(60, 40) == pytest.approx(0.0569 / 2, abs=1e-3)


def test_holm_anchor():
    np.testing.assert_allclose(holm([0.01, 0.03, 0.04]), [0.03, 0.06, 0.06])
    np.testing.assert_allclose(holm([0.04, 0.01, 0.03]), [0.06, 0.03, 0.06])


def test_durkalski_equals_mcnemar_without_clustering():
    rng = np.random.default_rng(0)
    a = rng.random(200) < 0.7
    b = rng.random(200) < 0.6
    clusters = np.arange(200)            # every clip its own participant
    stat, _ = durkalski(a, b, clusters)
    nb, nc = int(np.sum(a & ~b)), int(np.sum(~a & b))
    assert stat == pytest.approx((nb - nc) ** 2 / (nb + nc))


def test_durkalski_is_more_cautious_with_clustered_discordance():
    # All of A's wins come from one participant.
    a = np.array([True] * 20 + [True] * 80)
    b = np.array([False] * 20 + [True] * 80)
    clusters = np.array([0] * 20 + list(range(1, 81)))
    _, p_clustered = durkalski(a, b, clusters)
    assert p_clustered > 0.05 > mcnemar_exact(20, 0)


def test_replicability_count():
    # Eq. 4.3 with 16 values and alpha = 0.05 / 9.
    alpha = 0.05 / 9
    p = [1e-5] * 9 + [0.5] * 7
    assert replicability_count(p, alpha) == 9
    assert replicability_count([0.5] * 16, alpha) == 0
    p = [alpha / 16, alpha / 15 * 1.01] + [0.9] * 14
    assert replicability_count(p, alpha) == 1


def test_bootstrap_resamples_participants():
    participants = np.repeat(["p1", "p2", "p3"], [10, 10, 10])
    boot = ParticipantBootstrap(participants, n_resamples=2000, seed=1)
    assert boot.weights.sum(axis=1).tolist() == [3.0] * 2000
    a = np.ones(30, dtype=bool)
    b = np.ones(30, dtype=bool)
    b[:10] = False                        # A wins only on p1's clips
    dist = boot.accuracy_difference(a, b)
    # Each resample's difference is 100 * (copies of p1) / 3.
    assert set(np.round(dist, 6)) <= set(np.round([0.0, 100 / 3, 200 / 3, 100.0], 6))


def test_binary_metrics():
    m = binary_metrics([0, 0, 1, 1], [0, 1, 1, 1], level=[0, 2, 3, 3])
    assert m["accuracy"] == 0.75
    assert m["tp"] == 2 and m["fp"] == 1
    assert m["share_level0_predicted_positive"] == 0.0
    assert m["share_level2_predicted_positive"] == 1.0


# -- planned comparisons ----------------------------------------------------------------

def test_family_sizes_and_total():
    comps = C.planned_comparisons()
    counts = C.family_counts(comps)
    for arm in C.ARMS:
        for family in range(1, 9):
            assert counts[(family, arm)] == C.FAMILY_SIZES[family]
        assert sum(counts[(f, arm)] for f in range(1, 9)) == 273
    assert counts[(9, "both")] == 48
    assert len(comps) * 2 == 1188
    assert len({c.id for c in comps}) == len(comps)
    assert len(C.all_configs()) == 384


def test_outcome_rules():
    ci_in = [(-1, 1)] * 5
    ci_out = [(-1, 3)] * 5
    assert C.outcome([True] * 5, [3] * 5, ci_out) == (C.RELIABLE, 1)
    assert C.outcome([True] * 5, [-1.5] * 5, ci_in) == (C.RELIABLE_SMALL, -1)
    assert C.outcome([True] * 4 + [False], [3] * 5, ci_out) == (C.INCONCLUSIVE, 0)
    assert C.outcome([True] * 5, [3, 3, 3, 3, -1], ci_out) == (C.INCONCLUSIVE, 0)
    assert C.outcome([False] * 5, [0.5] * 5, ci_in) == (C.EQUIVALENT, 0)
    assert C.outcome([False] * 5, [0.5] * 5, [(-2, 2)] * 5) == (C.EQUIVALENT, 0)
    assert C.outcome([False] * 5, [0.5] * 5, [(-2.01, 2)] * 5) == (C.INCONCLUSIVE, 0)


def test_combined_outcome():
    r, e, i = (C.RELIABLE, 1), (C.EQUIVALENT, 0), (C.INCONCLUSIVE, 0)
    assert C.combined_outcome([r] * 4 + [i] * 2) == ">"
    assert C.combined_outcome([r] * 3 + [i] * 3) == "inconclusive"
    assert C.combined_outcome([r] * 4 + [(C.RELIABLE, -1)] + [i]) == "inconclusive"
    assert C.combined_outcome([(C.RELIABLE_SMALL, -1)] * 4 + [e] * 2) == "<"
    assert C.combined_outcome([e] * 4 + [i] * 2) == "≈"
    assert C.combined_outcome([e] * 5 + [r]) == "inconclusive"


def test_interpretation_tables_cover_every_cell():
    outcomes = (">", "≈", "<", "inconclusive")
    for row in outcomes:
        for col in outcomes:
            assert (row, col) in C.TABLE_44
    assert C.interpret_family4("<")[0] == "k-BOCPD > k-Changepoint"
    assert C.interpret_family8("<", "random")[0] == "Learned ≈ or < random"


def test_generalization():
    assert C.generalization(">", ">") == "general"
    assert C.generalization("≈", "≈") == "general"
    assert C.generalization(">", "<") == "not replicated"
    assert C.generalization(">", "inconclusive") == "not replicated"
    assert C.generalization("inconclusive", "inconclusive") == "inconclusive in both"
