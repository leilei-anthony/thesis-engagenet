"""The four ways of combining a clip's m <= k selected frames into one vector
(manuscript Section 4.5, "Combining the selected frames").

* mean: the average of the m frame vectors (d values).
* concat: the m frame vectors one after another, zeros for missing frames (d k values).
* mean_change: the mean, then (1/(m-1)) sum |z_{j+1} - z_j| feature by feature over
  standardized frames z (2 d values); 0 when m = 1.
* mean_selfsim: the mean, then the cosine similarity of every pair of standardized
  frames in temporal order, (0,1), (0,2), ..., (k-2,k-1) (d + k(k-1)/2 values); pairs
  involving a missing frame give 0.

The mean and concatenation use the frames as they are; only the change and the
similarities use frames standardized with training statistics, because raw landmark
coordinates are all positive and would make almost any two frames similar. Every
operation is masked by ``lengths``, so values past a clip's length never matter.
"""

import numpy as np

COMBINATIONS = ("mean", "concat", "mean_change", "mean_selfsim")
REPRESENTATIONS = ("concat", "mean_change", "mean_selfsim")   # compared with the mean
COSINE_EPS = 1e-12


class FrameScaler:
    """Per-feature mean and standard deviation over the real frames of the training
    clips (before SMOTE). A constant feature gets standard deviation 1."""

    def __init__(self, mean=None, std=None):
        self.mean = mean
        self.std = std

    def fit(self, frames, lengths):
        real = np.arange(frames.shape[1])[None, :] < np.asarray(lengths)[:, None]
        values = frames[real].astype(np.float64)
        self.mean = values.mean(axis=0)
        std = values.std(axis=0)
        std[std < 1e-12] = 1.0
        self.std = std
        return self

    @classmethod
    def identity(cls, dim):
        return cls(np.zeros(dim), np.ones(dim))

    def transform(self, frames, lengths):
        z = (frames.astype(np.float64) - self.mean) / self.std
        real = np.arange(frames.shape[1])[None, :] < np.asarray(lengths)[:, None]
        z[~real] = 0.0
        return z


def combined_dim(method, d, k):
    return {"mean": d, "concat": d * k, "mean_change": 2 * d,
            "mean_selfsim": d + k * (k - 1) // 2}[method]


def _mean(frames, lengths, real):
    total = np.where(real[:, :, None], frames, 0.0).sum(axis=1, dtype=np.float64)
    return total / np.asarray(lengths)[:, None]


def combine(frames, lengths, method, scaler):
    """frames: [N, k, d]; lengths: [N] with 1 <= m <= k. Returns [N, combined_dim]."""
    frames = np.asarray(frames)
    lengths = np.asarray(lengths)
    n, k, d = frames.shape
    if np.any(lengths < 1) or np.any(lengths > k):
        raise ValueError("every clip needs 1 to k frames")
    real = np.arange(k)[None, :] < lengths[:, None]
    mean = _mean(frames, lengths, real)
    if method == "mean":
        return mean
    if method == "concat":
        return np.where(real[:, :, None], frames, 0.0).reshape(n, k * d).astype(np.float64)
    z = scaler.transform(frames, lengths)
    if method == "mean_change":
        both = real[:, 1:] & real[:, :-1]
        steps = np.abs(np.diff(z, axis=1)) * both[:, :, None]
        change = steps.sum(axis=1) / np.maximum(lengths - 1, 1)[:, None]
        return np.concatenate([mean, change], axis=1)
    if method == "mean_selfsim":
        norms = np.linalg.norm(z, axis=2)
        pairs = [(i, j) for i in range(k) for j in range(i + 1, k)]
        sims = np.zeros((n, len(pairs)))
        for col, (i, j) in enumerate(pairs):
            both = real[:, i] & real[:, j]
            dot = np.einsum("nd,nd->n", z[:, i], z[:, j])
            sims[:, col] = np.where(both, dot / (norms[:, i] * norms[:, j] + COSINE_EPS), 0.0)
        return np.concatenate([mean, sims], axis=1)
    raise ValueError(f"unknown combination {method}")
