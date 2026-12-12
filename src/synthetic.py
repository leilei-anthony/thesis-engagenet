"""A made-up stand-in for the extraction backend, for testing the pipeline before ethics
approval. No video is read: each clip's first- and second-pass outputs are generated
from its id, in the same format as ``feature_extraction.MediaPipeBackend``.

The made-up clips have the features the pipeline must handle: gaps where the face is
lost, clips with no valid frame, short clips, posture shifts, and a few "cue" frames
whose landmarks and features carry the label, so that classifiers and the learned
selector have something to learn and frame selection can matter.
"""

import time
import zlib

import numpy as np

from feature_extraction import (
    CROP_SIZE, FACE_DIM, LEARNED_DIM, N_LANDMARKS, OCCLUSION_REGIONS, POSE_DIM, SCAN_STEP,
)

_BASIS = np.random.default_rng(12345)
FACE_TEMPLATE = _BASIS.uniform(0.35, 0.65, size=(N_LANDMARKS, 2))
CUE_DIRECTION = _BASIS.normal(size=(N_LANDMARKS, 2))
CUE_DIRECTION -= CUE_DIRECTION.mean(axis=0)
CUE_DIRECTION /= np.linalg.norm(CUE_DIRECTION)
BLEND_CUE = _BASIS.uniform(0.2, 0.8, size=52)
LEARNED_PROJECTION = _BASIS.normal(size=(64, LEARNED_DIM)) / 8
# What each grayed-out region hides from the made-up network: some of its 64 inputs.
REGION_MASKS = np.ones((len(OCCLUSION_REGIONS), 64))
for _r, _hidden in enumerate((slice(9, 23), slice(1, 6), slice(23, 52), slice(52, 64))):
    REGION_MASKS[_r, _hidden] = 0.0


def _rng(clip_id, salt=0):
    return np.random.default_rng([zlib.crc32(clip_id.encode("utf-8")), salt])


def _world(clip, config):
    """Everything about one made-up clip, regenerated identically in both passes."""
    syn = config.get("synthetic", {})
    rng = _rng(clip.clip_id)
    kind = rng.random()
    n_frames = int(syn.get("frames", 300))
    if kind < syn.get("short_clip_rate", 0.04):
        n_frames = int(rng.integers(8, 30))                  # 4-14 scanned frames
    n_scan = (n_frames + SCAN_STEP - 1) // SCAN_STEP
    face = np.ones(n_scan, dtype=bool)
    if kind > 1 - syn.get("no_face_rate", 0.03):
        face[:] = False
    else:
        lost = False
        for t in range(n_scan):                              # gaps: look-aways
            lost = rng.random() < (0.7 if lost else 0.03)
            face[t] = not lost
    pose_found = rng.random(n_scan) > 0.1
    valid = face & (rng.random(n_scan) > 0.02)               # a few fail the shoulder check
    # Landmarks: a face that drifts, shifts posture now and then, and shows the cue.
    drift = np.cumsum(rng.normal(0, 0.0007, size=(n_scan, 1, 2)), axis=0)
    shifts = np.zeros((n_scan, 1, 2))
    for t in rng.integers(0, max(n_scan, 1), size=int(rng.integers(0, 4))):
        shifts[t:] += rng.normal(0, 0.01, size=(1, 1, 2))
    sign = 1.0 if clip.y == 1 else -1.0
    cue = np.zeros(n_scan)
    for t in rng.choice(n_scan, size=min(n_scan, int(rng.integers(2, 5))), replace=False):
        cue[max(0, t - 2):t + 3] = sign * np.array([0.5, 1, 1, 1, 0.5])[: len(cue[max(0, t - 2):t + 3])]
    landmarks = (FACE_TEMPLATE[None] + drift + shifts
                 + 0.02 * cue[:, None, None] * CUE_DIRECTION[None]
                 + rng.normal(0, 0.0008, size=(n_scan, N_LANDMARKS, 2)))
    pose = rng.uniform(0, 1, size=(n_scan, POSE_DIM)).astype(np.float32)
    pose[~pose_found] = np.nan
    return {"n_frames": n_frames, "n_scan": n_scan, "face": face, "valid": valid,
            "pose": pose, "landmarks": landmarks.astype(np.float32), "cue": cue}


def _hash(clip_id, frame):
    return zlib.crc32(f"{clip_id}#{frame}".encode()) | (1 << 40)


class SyntheticBackend:
    def __init__(self, config, stage):
        self.config = config
        self.stage = stage

    def first_pass(self, clip):
        start = time.perf_counter()
        w = _world(clip, self.config)
        scanned = np.arange(w["n_scan"], dtype=np.int32) * SCAN_STEP
        # The head, 50 cm in front of the camera, turned a little about the vertical axis.
        yaw = np.radians(_rng(clip.clip_id, 2).normal(0, 12, size=int(w["valid"].sum())))
        transform = np.tile(np.eye(4, dtype=np.float32), (len(yaw), 1, 1))
        transform[:, 0, 0] = transform[:, 2, 2] = np.cos(yaw)
        transform[:, 0, 2], transform[:, 2, 0] = np.sin(yaw), -np.sin(yaw)
        transform[:, 2, 3] = -50.0
        return {
            "n_frames": np.int64(w["n_frames"]),
            "fps": np.float64(30.0),
            "read_fps": np.float64(30.0),
            "frame_size": np.array([720, 1280], dtype=np.int64),
            "scanned_idx": scanned,
            "face": w["face"],
            "pose": w["pose"],
            "valid": w["valid"],
            "frame_hash": np.array([_hash(clip.clip_id, f) for f in scanned], dtype=np.uint64),
            "landmarks": w["landmarks"][w["valid"]],
            "transform": transform,
            "seconds": np.float64(time.perf_counter() - start),
        }

    def second_pass(self, clip, frames, pass1, occlude=False):
        w = _world(clip, self.config)
        m = len(frames)
        rng = _rng(clip.clip_id, 1)
        face_features = np.full((m, FACE_DIM), np.nan, dtype=np.float32)
        face_found = np.zeros(m, dtype=bool)
        learned = np.zeros((m, LEARNED_DIM), dtype=np.float32)
        crops = np.zeros((m, CROP_SIZE, CROP_SIZE), dtype=np.uint8)
        occluded = np.zeros((m, len(OCCLUSION_REGIONS), LEARNED_DIM), dtype=np.float32)
        for i, frame in enumerate(frames):
            scan = int(frame) // SCAN_STEP
            if _hash(clip.clip_id, frame) != int(pass1["frame_hash"][scan]):
                raise RuntimeError("hash mismatch")
            cue = w["cue"][scan]
            noise = np.random.default_rng([zlib.crc32(clip.clip_id.encode()), int(frame)])
            blend = np.clip(0.3 + 0.4 * cue * BLEND_CUE + noise.normal(0, 0.1, 52), 0, 1)
            z = noise.normal(0, 0.01, size=(N_LANDMARKS, 1))
            coords = np.concatenate([w["landmarks"][scan], z], axis=1).reshape(-1)
            if noise.random() > 0.03:
                face_features[i] = np.concatenate([blend, coords])
                face_found[i] = True
            hidden = np.concatenate([blend, w["landmarks"][scan, :6].reshape(-1)])[:64]
            learned[i] = np.tanh(hidden @ LEARNED_PROJECTION + noise.normal(0, 0.05, LEARNED_DIM))
            crops[i] = noise.integers(0, 256, size=(CROP_SIZE, CROP_SIZE))
            if occlude:
                occluded[i] = np.tanh((REGION_MASKS * hidden) @ LEARNED_PROJECTION)
        del rng
        out = {
            "frame_idx": np.array(frames, dtype=np.int32),
            "face_features": face_features,
            "face_found": face_found,
            "mp_seconds": np.full(m, 1e-4),
            "learned": learned,
            "learned_seconds": np.full(m, 1e-4),
            "crop_box": np.zeros((m, 4), dtype=np.int32),
            "crop48": crops,
            "occluded_seconds": np.full(m, 1e-4 if occlude else 0.0),
        }
        if occlude:
            out["learned_occluded"] = occluded
        return out
