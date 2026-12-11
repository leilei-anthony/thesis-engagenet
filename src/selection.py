"""Frame selection rules (manuscript Section 4.4).

Every rule works on the valid frames of one clip, V = (f_1, ..., f_n), given by their
positions among the scanned frames (``scan_pos``, sorted) and, for the content-based
rules, their 2-D landmarks. Rules return positions into V (0-based, sorted, distinct).

* When n <= k every rule keeps all n frames.
* Two valid frames are adjacent when they were scanned one after the other; a run is
  a maximal stretch of adjacent valid frames. The content-based and learned rules
  work within runs. Minimum separations are counted in scanned frames, so a gap of
  invalid frames counts toward the separation.
* Random selection depends on the version (seed 41 + i); learned selection on the
  selectors of that version. The other rules are deterministic.

This module needs numpy and scipy only, so it can be tested without MediaPipe.
"""

import zlib
from dataclasses import dataclass

import numpy as np
from scipy.signal import find_peaks
from scipy.special import gammaln, logsumexp

SCAN_STEP = 2            # pass 1 reads every second frame
MIN_SEPARATION = 7       # scanned frames (14 video frames)
SMOOTH_WINDOW = 5        # moving average of the velocity, within each run
N_LANDMARKS = 478

BOCPD_COMPONENTS = 3
BOCPD_HAZARD = 1 / 20
BOCPD_CAP = 50           # run lengths are not tracked beyond 50 scanned frames
BOCPD_LAG = 7            # L: the score waits for L frames, and needs L on each side
BOCPD_PRIOR = (0.0, 1.0, 2.0, 1.0)   # normal-inverse-gamma: mu0, kappa0, alpha0, beta0

BUDGETS = (3, 5, 7)
VERSIONS = (1, 2, 3, 4, 5)


def version_seed(version):
    """Version i uses seed 41 + i (42 to 46)."""
    return 41 + version


@dataclass(frozen=True)
class Condition:
    id: str
    rule: str   # "sme" | "positional" | "random" | "changepoint" | "bocpd" | "learned"
    k: int

    @property
    def versioned(self):
        """Random and learned selection differ between versions; the others don't."""
        return self.rule in ("random", "learned")


RULE_PREFIX = {"sme": "sme", "positional": "pos", "random": "rand", "changepoint": "cp",
               "bocpd": "bocpd", "learned": "learned"}

# The 16 conditions, in the order of Table 4.1.
CONDITIONS = (Condition("sme3", "sme", 3),) + tuple(
    Condition(f"{RULE_PREFIX[rule]}{k}", rule, k)
    for rule in ("positional", "random", "changepoint", "bocpd", "learned")
    for k in BUDGETS
)
CONDITION_BY_ID = {c.id: c for c in CONDITIONS}
CONTENT_RULES = ("changepoint", "bocpd")


def condition_id(rule, k):
    return f"{RULE_PREFIX[rule]}{k}"


# --------------------------------------------------------------------------------------
# Runs and peaks
# --------------------------------------------------------------------------------------

def runs(scan_pos):
    """(start, stop) slices into V of each run of adjacent valid frames."""
    scan_pos = np.asarray(scan_pos)
    if len(scan_pos) == 0:
        return []
    breaks = np.flatnonzero(np.diff(scan_pos) != 1) + 1
    starts = np.concatenate([[0], breaks])
    stops = np.concatenate([breaks, [len(scan_pos)]])
    return list(zip(starts.tolist(), stops.tolist()))


def select_by_distance(positions, priority, distance):
    """Which peaks to keep so that kept peaks are at least ``distance`` apart.

    A port of scipy's ``_select_by_peak_distance`` (used by ``find_peaks``), applied to
    scanned-frame positions instead of array indices, so that gaps count. Higher peaks
    are kept first; on a clip with a single run this gives exactly ``find_peaks``'s
    choice.
    """
    positions = np.asarray(positions)
    priority = np.asarray(priority)
    size = len(positions)
    keep = np.ones(size, dtype=bool)
    order = np.argsort(priority)
    for i in range(size - 1, -1, -1):
        j = order[i]
        if not keep[j]:
            continue
        k = j - 1
        while k >= 0 and positions[j] - positions[k] < distance:
            keep[k] = False
            k -= 1
        k = j + 1
        while k < size and positions[k] - positions[j] < distance:
            keep[k] = False
            k += 1
    return keep


def peak_candidates(scores, scan_pos):
    """Local maxima of a per-frame score within each run (``find_peaks`` without a
    distance, so a run's first and last frames are never peaks). Returns positions into
    V and their heights, in temporal order."""
    scores = np.asarray(scores, dtype=np.float64)
    idx = []
    for start, stop in runs(scan_pos):
        peaks, _ = find_peaks(scores[start:stop])
        idx.extend((peaks + start).tolist())
    idx = np.array(idx, dtype=np.int64)
    return idx, scores[idx]


def top_peaks(candidates, heights, scan_pos, k, distance=MIN_SEPARATION):
    """Peaks at least ``distance`` scanned frames apart, the k highest, in temporal order.
    Fewer than k when there are fewer peaks; none when there is no peak."""
    candidates = np.asarray(candidates, dtype=np.int64)
    if len(candidates) == 0:
        return []
    scan_pos = np.asarray(scan_pos)
    keep = select_by_distance(scan_pos[candidates], heights, distance)
    candidates, heights = candidates[keep], np.asarray(heights)[keep]
    top = candidates[np.argsort(heights)[-k:]]
    return sorted(top.tolist())


# --------------------------------------------------------------------------------------
# Position-based and random rules
# --------------------------------------------------------------------------------------

def select_sme(n):
    """First, middle and last valid frames: f_1, f_{floor(n/2)+1}, f_n."""
    if n <= 3:
        return list(range(n))
    return [0, n // 2, n - 1]


def select_positional(n, k):
    """Center of each of k equal segments: f_{floor((j - 1/2) n / k) + 1}, integers only."""
    if n <= k:
        return list(range(n))
    return [((2 * j - 1) * n) // (2 * k) for j in range(1, k + 1)]


def random_order(scan_pos, seed, clip_id, distance=MIN_SEPARATION):
    """The draw's order of preference. The valid frames are shuffled once; frames are
    kept in that order, skipping any within ``distance - 1`` scanned frames of one
    already kept; the skipped frames follow, in the same order. The first k of this
    order are the draw at budget k, so draws are nested across k."""
    scan_pos = np.asarray(scan_pos)
    n = len(scan_pos)
    rng = np.random.default_rng([seed, zlib.crc32(clip_id.encode("utf-8"))])
    order = rng.permutation(n)
    kept, skipped = [], []
    kept_pos = []
    for i in order.tolist():
        p = scan_pos[i]
        if all(abs(p - q) >= distance for q in kept_pos):
            kept.append(i)
            kept_pos.append(p)
        else:
            skipped.append(i)
    return kept + skipped


def select_random(scan_pos, k, seed, clip_id):
    n = len(scan_pos)
    if n <= k:
        return list(range(n))
    return sorted(random_order(scan_pos, seed, clip_id)[:k])


# --------------------------------------------------------------------------------------
# k-Changepoint: velocity peaks
# --------------------------------------------------------------------------------------

def centered_landmarks(landmarks):
    """Each frame's 2-D landmarks minus their mean (Equation 4.1). [n, 478, 2]."""
    landmarks = np.asarray(landmarks, dtype=np.float64)
    return landmarks - landmarks.mean(axis=1, keepdims=True)


def landmark_velocity(landmarks):
    """Equation 4.1 between consecutive frames of one run: n - 1 values, unsmoothed."""
    centered = centered_landmarks(landmarks)
    if len(centered) < 2:
        return np.zeros(0)
    diff = np.diff(centered, axis=0)
    return np.sqrt(np.sum(diff ** 2, axis=(1, 2)))


def smooth_velocity(v):
    """Five-frame moving average, then the last value repeated, so the result has one
    value per frame and the velocity between f_t and f_t+1 belongs to f_t, as in the
    preliminary study. Equal to ``np.convolve(v, w, "same")`` when len(v) >= 5 and of
    the right length below that (review fix C14)."""
    v = np.asarray(v, dtype=np.float64)
    if len(v) == 0:
        return np.zeros(1)
    half = SMOOTH_WINDOW // 2
    s = np.convolve(v, np.ones(SMOOTH_WINDOW) / SMOOTH_WINDOW, mode="full")[half: half + len(v)]
    return np.pad(s, (0, 1), mode="edge")


def changepoint_scores(landmarks, scan_pos):
    """Smoothed velocity of every valid frame, computed within each run. A run of one
    frame has no velocity and gets 0."""
    n = len(scan_pos)
    scores = np.zeros(n)
    landmarks = np.asarray(landmarks)
    for start, stop in runs(scan_pos):
        scores[start:stop] = smooth_velocity(landmark_velocity(landmarks[start:stop]))
    return scores


# --------------------------------------------------------------------------------------
# k-BOCPD: beginnings of lasting changes
# --------------------------------------------------------------------------------------

def bocpd_signal(landmarks, n_components=BOCPD_COMPONENTS):
    """The clip's first three principal components of the centered landmarks (956
    values per frame), all divided by the standard deviation of the first. None when
    the landmarks don't vary."""
    n = len(landmarks)
    if n < 2:
        return None
    x = centered_landmarks(landmarks).reshape(n, -1)
    x = x - x.mean(axis=0)
    u, s, _ = np.linalg.svd(x, full_matrices=False)
    scores = u[:, :n_components] * s[:n_components]
    if scores.shape[1] < n_components:
        scores = np.pad(scores, ((0, 0), (0, n_components - scores.shape[1])))
    sd = scores[:, 0].std()
    if not np.isfinite(sd) or sd <= 1e-12:
        return None
    return scores / sd


def _student_t_logpdf(x, mu, kappa, alpha, beta):
    """Predictive density of the next value under a normal-inverse-gamma posterior:
    Student-t with 2 alpha degrees of freedom, squared scale beta (kappa + 1) / (alpha kappa)."""
    nu = 2 * alpha
    scale2 = beta * (kappa + 1) / (alpha * kappa)
    return (gammaln((nu + 1) / 2) - gammaln(nu / 2) - 0.5 * np.log(nu * np.pi * scale2)
            - (nu + 1) / 2 * np.log1p((x - mu) ** 2 / (scale2 * nu)))


def _nig_update(mu, kappa, alpha, beta, x):
    return ((kappa * mu + x) / (kappa + 1), kappa + 1, alpha + 0.5,
            beta + kappa * (x - mu) ** 2 / (2 * (kappa + 1)))


def bocpd_forward(x, hazard=BOCPD_HAZARD, cap=BOCPD_CAP, lag=BOCPD_LAG, prior=BOCPD_PRIOR):
    """Forward score of every frame of one run, s_t = P(r_{t+L-1} = L | f_1..f_{t+L-1})
    (Equation 4.2), where the run length r counts the current frame. Components are
    independent Gaussians with unknown mean and variance. Run lengths beyond ``cap``
    are dropped and the rest renormalized. Frames whose score can't be computed get 0.

    x: [r, D]. Returns [r]."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    r, d = x.shape
    scores = np.zeros(r)
    if r == 0:
        return scores
    p_mu, p_kappa, p_alpha, p_beta = (np.full((1, d), float(v)) for v in prior)
    log_h, log_1mh = np.log(hazard), np.log1p(-hazard)
    # After the first frame there is one run length (1). Index i holds run length i + 1.
    stats = _nig_update(p_mu, p_kappa, p_alpha, p_beta, x[0:1])
    logpost = np.zeros(1)
    for t in range(1, r):
        xt = x[t:t + 1]
        grow = logpost + log_1mh + _student_t_logpdf(xt, *stats).sum(axis=1)
        new = logsumexp(logpost) + log_h + _student_t_logpdf(xt, p_mu, p_kappa, p_alpha, p_beta).sum()
        logpost = np.concatenate([[new], grow])[:cap]
        fresh = _nig_update(p_mu, p_kappa, p_alpha, p_beta, xt)
        grown = _nig_update(*stats, xt)
        stats = tuple(np.concatenate([a, b])[:cap] for a, b in zip(fresh, grown))
        logpost = logpost - logsumexp(logpost)
        start = t - lag + 1   # the frame at which a segment of length `lag` began
        if start >= 1 and len(logpost) >= lag:
            scores[start] = np.exp(logpost[lag - 1])
    return scores


def bocpd_two_way(x, lag=BOCPD_LAG, **kwargs):
    """Forward and backward scores averaged. The backward score of frame t is the
    reversed-order score of the segment that ends at f_{t-1}, i.e. of the same boundary
    between f_{t-1} and f_t. Only frames with at least ``lag`` frames on each side
    (0-based t in [lag, r - lag]) are scored; the rest get 0, so a run needs at least
    2 * lag frames to have any score."""
    x = np.asarray(x, dtype=np.float64)
    r = len(x)
    if r < 2 * lag:
        return np.zeros(r)
    forward = bocpd_forward(x, lag=lag, **kwargs)
    backward = np.roll(bocpd_forward(x[::-1].copy(), lag=lag, **kwargs)[::-1], 1)
    backward[0] = 0.0
    scores = (forward + backward) / 2
    scores[:lag] = 0.0
    scores[r - lag + 1:] = 0.0
    return scores


def bocpd_scores(landmarks, scan_pos):
    """The k-BOCPD score of every valid frame: PCA over the whole clip, BOCPD within
    each run."""
    n = len(scan_pos)
    scores = np.zeros(n)
    signal = bocpd_signal(landmarks)
    if signal is None:
        return scores
    for start, stop in runs(scan_pos):
        scores[start:stop] = bocpd_two_way(signal[start:stop])
    return scores


# --------------------------------------------------------------------------------------
# All conditions of one clip
# --------------------------------------------------------------------------------------

def select_from_scores(scores, scan_pos, k):
    """Content-based and learned selection from a per-frame score."""
    if len(scan_pos) <= k:
        return list(range(len(scan_pos)))
    candidates, heights = peak_candidates(scores, scan_pos)
    return top_peaks(candidates, heights, scan_pos, k)


def select_clip(clip_id, scan_pos, landmarks, learned_scores=None, versions=VERSIONS):
    """Selections of every condition for one clip.

    learned_scores: {version: per-frame attention weights}, or None to skip the learned
    conditions (before the selectors are trained). Returns ``(selections, info)``:
    selections maps a condition id to positions into V, or, for random and learned
    selection, to {version: positions}; info holds counts for the outcome log.
    """
    scan_pos = np.asarray(scan_pos)
    n = len(scan_pos)
    selections = {"sme3": select_sme(n)}
    for k in BUDGETS:
        selections[f"pos{k}"] = select_positional(n, k)
    orders = {v: random_order(scan_pos, version_seed(v), clip_id) for v in versions} if n else {}
    for k in BUDGETS:
        selections[f"rand{k}"] = {
            v: (list(range(n)) if n <= k else sorted(orders[v][:k])) for v in versions
        }
    info = {"n_valid": int(n), "n_runs": len(runs(scan_pos))}
    content = {}
    if n > min(BUDGETS):
        content["changepoint"] = changepoint_scores(landmarks, scan_pos)
        content["bocpd"] = bocpd_scores(landmarks, scan_pos)
    for rule in CONTENT_RULES:
        if rule in content:
            candidates, heights = peak_candidates(content[rule], scan_pos)
            info[f"{rule}_candidates"] = int(
                select_by_distance(scan_pos[candidates], heights, MIN_SEPARATION).sum()
            ) if len(candidates) else 0
        for k in BUDGETS:
            if n <= k:
                selections[condition_id(rule, k)] = list(range(n))
            else:
                selections[condition_id(rule, k)] = top_peaks(candidates, heights, scan_pos, k)
    if learned_scores is not None:
        for k in BUDGETS:
            selections[f"learned{k}"] = {
                v: select_from_scores(learned_scores[v], scan_pos, k) for v in versions
            }
    return selections, info


def selection_list(selections, cid, version):
    """The positions chosen by condition ``cid`` in ``version``."""
    value = selections[cid]
    if isinstance(value, dict):
        return value[version] if version in value else value[str(version)]
    return value
