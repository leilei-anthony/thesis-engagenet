"""Statistical tests and metrics (manuscript Section 4.6).

* Exact McNemar test on two configurations' correctness on the same clips, two-sided,
  and one-sided for the replicability count.
* The Durkalski et al. (2003) adjustment of McNemar's test for clustered data, with
  participants as clusters.
* Holm-Bonferroni adjustment.
* The replicability count of Dror et al. (2017), Equation 4.3.
* Participant bootstrap of the accuracy difference: each resample draws the test
  participants with replacement and takes all their clips for both configurations.
* Binary metrics: accuracy, macro F1, per-class F1, MCC, confusion matrix, and the share
  of clips at levels 0, 1 and 2 predicted Highly-Engaged.
"""

import numpy as np
from scipy import stats as sps
from sklearn.metrics import confusion_matrix, f1_score, matthews_corrcoef

ALPHA = 0.05
EQUIVALENCE_MARGIN = 2.0          # accuracy points
N_BOOTSTRAP = 10_000
BOOTSTRAP_SEED = 20261208


def discordant(correct_a, correct_b):
    correct_a = np.asarray(correct_a, dtype=bool)
    correct_b = np.asarray(correct_b, dtype=bool)
    return int(np.sum(correct_a & ~correct_b)), int(np.sum(~correct_a & correct_b))


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value. b: only A correct; c: only B correct."""
    n = b + c
    if n == 0:
        return 1.0
    return float(sps.binomtest(b, n, 0.5, alternative="two-sided").pvalue)


def mcnemar_one_sided(b, c):
    """Exact p-value for 'A is better than B' (more clips only A gets right)."""
    n = b + c
    if n == 0:
        return 1.0
    return float(sps.binomtest(b, n, 0.5, alternative="greater").pvalue)


def durkalski(correct_a, correct_b, clusters):
    """McNemar's test adjusted for clustered pairs (Durkalski et al., 2003):
    X^2 = (sum_k (b_k - c_k))^2 / sum_k (b_k - c_k)^2, chi-square with 1 degree of
    freedom. It equals McNemar's (b - c)^2 / (b + c) when no cluster has more than one
    discordant pair. Returns (statistic, p)."""
    correct_a = np.asarray(correct_a, dtype=bool)
    correct_b = np.asarray(correct_b, dtype=bool)
    clusters = np.asarray(clusters)
    _, cluster_index = np.unique(clusters, return_inverse=True)
    diff = (correct_a & ~correct_b).astype(np.int64) - (~correct_a & correct_b).astype(np.int64)
    per_cluster = np.bincount(cluster_index, weights=diff)
    denominator = float(np.sum(per_cluster ** 2))
    if denominator == 0:
        return 0.0, 1.0
    statistic = float(per_cluster.sum() ** 2 / denominator)
    return statistic, float(sps.chi2.sf(statistic, df=1))


def holm(p_values):
    """Holm-Bonferroni adjusted p-values, in the input order."""
    p = np.asarray(p_values, dtype=float)
    m = len(p)
    adjusted = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(np.argsort(p, kind="stable")):
        running = max(running, (m - rank) * p[idx])
        adjusted[idx] = min(1.0, running)
    return adjusted


def replicability_count(p_values, alpha):
    """Equation 4.3: k_hat = max{u : (N - v + 1) p_(v) <= alpha for every v <= u}, 0
    when even the smallest p fails."""
    p = np.sort(np.asarray(p_values, dtype=float))
    n = len(p)
    k_hat = 0
    for v in range(1, n + 1):
        if (n - v + 1) * p[v - 1] <= alpha:
            k_hat = v
        else:
            break
    return k_hat


class ParticipantBootstrap:
    """Resampling weights for the participants of one test split: weights[b, p] is how
    often participant p is drawn in resample b. One matrix serves every comparison of
    the split, so all intervals use the same resamples."""

    def __init__(self, participants, n_resamples=N_BOOTSTRAP, seed=BOOTSTRAP_SEED):
        self.participants, self.cluster = np.unique(np.asarray(participants), return_inverse=True)
        n = len(self.participants)
        rng = np.random.default_rng(seed)
        draws = rng.integers(0, n, size=(n_resamples, n))
        self.weights = np.zeros((n_resamples, n), dtype=np.float64)
        rows = np.repeat(np.arange(n_resamples), n)
        np.add.at(self.weights, (rows, draws.reshape(-1)), 1.0)

    def accuracy_difference(self, correct_a, correct_b, mask=None):
        """Bootstrap distribution of accuracy(A) - accuracy(B), in points."""
        diff = np.asarray(correct_a, float) - np.asarray(correct_b, float)
        ones = np.ones_like(diff)
        if mask is not None:
            diff, ones = diff * mask, ones * mask
        n_p = len(self.participants)
        per_diff = np.bincount(self.cluster, weights=diff, minlength=n_p)
        per_count = np.bincount(self.cluster, weights=ones, minlength=n_p)
        counts = self.weights @ per_count
        with np.errstate(invalid="ignore", divide="ignore"):
            return 100.0 * (self.weights @ per_diff) / counts

    @staticmethod
    def interval(distribution, level):
        tail = (1 - level) / 2 * 100
        finite = distribution[np.isfinite(distribution)]
        low, high = np.percentile(finite, [tail, 100 - tail])
        return float(low), float(high)


def binary_metrics(y_true, y_pred, level=None):
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    out = {
        "accuracy": float(np.mean(y_true == y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", labels=[0, 1], zero_division=0)),
        "f1_negative": float(f1_score(y_true, y_pred, pos_label=0, zero_division=0)),
        "f1_positive": float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "mcc": float(matthews_corrcoef(y_true, y_pred)),
        "tn": int(cm[0, 0]), "fp": int(cm[0, 1]), "fn": int(cm[1, 0]), "tp": int(cm[1, 1]),
    }
    if level is not None:
        level = np.asarray(level, dtype=int)
        for lv in (0, 1, 2):
            at = level == lv
            out[f"share_level{lv}_predicted_positive"] = (
                float(np.mean(y_pred[at] == 1)) if at.any() else float("nan"))
    return out
