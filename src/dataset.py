"""Loading the assembled features of one selection condition (manuscript Sections
4.2-4.3).

The assemble stage writes, for each dataset and split, one row per extracted frame:
``mediapipe.npy`` (1,518 raw values, NaN where missing), ``learned.npy`` (1,280),
``frame_index.csv`` (clip, frame, fill flags, timing), ``selections.json`` (every
condition's frames, as video frame indices), ``clips.csv`` and ``common_clips.txt``.

``load_feature_set`` gathers the frames one condition selected for the common clips,
in temporal order. ``fill_missing`` replaces missing MediaPipe values with their mean in
the training split and appends the two fill indicators (1,520 values).
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from datasets import LABEL_MAP, POSITIVE_LEVEL, SNP_LABEL  # noqa: F401 - re-exported
from feature_extraction import LEARNED_DIM, MEDIAPIPE_DIM, RAW_DIM
from selection import CONDITION_BY_ID, selection_list
from tables import read_table

ARMS = ("mediapipe", "learned")
ARM_DIM = {"mediapipe": MEDIAPIPE_DIM, "learned": LEARNED_DIM}
ARRAY_FILE = {"mediapipe": "mediapipe.npy", "learned": "learned.npy"}


@dataclass
class FeatureSet:
    arm: str
    condition: str
    version: int
    split: str
    k: int
    frames: np.ndarray      # float32 [N, k, d]; positions >= lengths[i] are 0
    lengths: np.ndarray     # int64 [N], 1..k
    level: np.ndarray       # int64 [N], 0..3
    clip_ids: list
    participants: list
    missing: np.ndarray = field(default=None)   # bool [N, k, 2]: pose, face filled (MediaPipe)

    @property
    def y(self):
        return (self.level >= POSITIVE_LEVEL).astype(np.int64)

    def real(self):
        """Mask of real frames, [N, k]."""
        return np.arange(self.k)[None, :] < self.lengths[:, None]


class SplitStore:
    """The assembled features of one dataset and split, memory-mapped."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.index = read_table(self.directory / "frame_index.csv")
        self.row = {(c, int(f)): i for i, (c, f) in
                    enumerate(zip(self.index["clip_id"], self.index["frame_idx"]))}
        self.selections = json.loads((self.directory / "selections.json").read_text())
        self.clips = read_table(self.directory / "clips.csv").set_index("clip_id")
        self.common = [c for c in (self.directory / "common_clips.txt").read_text().splitlines() if c]
        self._arrays = {}

    def array(self, arm):
        if arm not in self._arrays:
            self._arrays[arm] = np.load(self.directory / ARRAY_FILE[arm], mmap_mode="r")
        return self._arrays[arm]


def load_feature_set(store, split, arm, condition, version):
    """Frames chosen by ``condition`` in ``version`` for the common clips, sorted by clip."""
    k = CONDITION_BY_ID[condition].k
    clip_ids = sorted(store.common)
    n = len(clip_ids)
    dim = RAW_DIM if arm == "mediapipe" else LEARNED_DIM
    frames = np.zeros((n, k, dim), dtype=np.float32)
    missing = np.zeros((n, k, 2), dtype=bool)
    lengths = np.zeros(n, dtype=np.int64)
    array = store.array(arm)
    pose_missing = store.index["pose_missing"].to_numpy(bool)
    face_missing = store.index["face_missing"].to_numpy(bool)
    for i, clip in enumerate(clip_ids):
        chosen = selection_list(store.selections[clip], condition, version)
        if not 1 <= len(chosen) <= k:
            raise ValueError(f"{clip}: {condition} v{version} has {len(chosen)} frames")
        rows = [store.row[(clip, int(f))] for f in chosen]
        frames[i, : len(rows)] = array[rows]
        missing[i, : len(rows), 0] = pose_missing[rows]
        missing[i, : len(rows), 1] = face_missing[rows]
        lengths[i] = len(rows)
    info = store.clips.loc[clip_ids]
    return FeatureSet(arm, condition, int(version), split, k, frames, lengths,
                      info["level"].to_numpy(np.int64), clip_ids,
                      info["participant"].astype(str).tolist(), missing)


def fill_missing(train, *others):
    """MediaPipe arm: missing values become their mean over the training split's real
    frames of this feature set; two indicators record whether a frame's pose and face
    values were filled. Zero is not used, since it is a valid coordinate and score.
    The learned arm has no missing values and is returned unchanged."""
    if train.arm != "mediapipe":
        return (train,) + others
    values = train.frames[train.real()].astype(np.float64)
    present = ~np.isnan(values)
    counts = present.sum(axis=0)
    sums = np.where(present, values, 0.0).sum(axis=0)
    # A column missing in every training frame (never in practice) is filled with 0.
    mean = np.where(counts > 0, sums / np.maximum(counts, 1), 0.0).astype(np.float32)
    out = []
    for fs in (train,) + others:
        x = fs.frames
        filled = np.where(np.isnan(x), mean[None, None, :], x)
        indicators = fs.missing.astype(np.float32)
        frames = np.concatenate([filled, indicators], axis=2)
        frames[~fs.real()] = 0.0
        out.append(FeatureSet(fs.arm, fs.condition, fs.version, fs.split, fs.k, frames,
                              fs.lengths, fs.level, fs.clip_ids, fs.participants, fs.missing))
    return tuple(out)

