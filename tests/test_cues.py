"""Tests of the cue measures (src/cues.py) on made-up landmarks with known answers."""

import itertools

import numpy as np
import pytest

import cues
from feature_extraction import N_LANDMARKS, POSE_DIM, SCAN_STEP, read_rate, scan_targets

SQUARE = (100, 100)   # frame height, width: normalized units are the same on both axes


def face(n=1, gaze=0.0, opening=0.3, width=0.1):
    """Landmarks [n, 478, 2] with two eyes of the given width, irises shifted right by
    ``gaze`` eye widths, and eyelids ``opening`` eye widths apart."""
    lm = np.full((n, N_LANDMARKS, 2), 0.5)
    for eye, cx in zip(cues.EYES, (0.35, 0.65)):
        a, b = eye["corners"]
        lm[:, a] = (cx - width / 2, 0.4)
        lm[:, b] = (cx + width / 2, 0.4)
        lm[:, eye["iris"]] = (cx + gaze * width, 0.4)
        upper, lower = eye["lids"]
        lm[:, upper] = (cx, 0.4 - opening * width / 2)
        lm[:, lower] = (cx, 0.4 + opening * width / 2)
    return lm


def test_eye_measures_are_fractions_of_eye_width():
    gaze, opening = cues.eye_measures(face(gaze=0.2, opening=0.25), SQUARE)
    assert gaze == pytest.approx([0.2]) and opening == pytest.approx([0.25])
    # Same face, bigger in the frame: same fractions.
    gaze2, opening2 = cues.eye_measures(face(gaze=0.2, opening=0.25, width=0.2), SQUARE)
    assert gaze2 == pytest.approx(gaze) and opening2 == pytest.approx(opening)


def test_landmarks_are_scaled_to_square_units_first():
    # In a 2:1 frame a normalized vertical step is half as long as a horizontal one.
    lm = face(opening=0.4)
    _, square = cues.eye_measures(lm, (100, 100))
    _, wide = cues.eye_measures(lm, (100, 200))
    assert wide == pytest.approx(square / 2)


def test_head_angle():
    def turned(deg, distance=-50.0):
        t = np.radians(deg)
        m = np.eye(4)
        m[0, 0] = m[2, 2] = np.cos(t)
        m[0, 2], m[2, 0] = np.sin(t), -np.sin(t)
        m[2, 3] = distance
        return m

    angles = cues.head_angle(np.stack([turned(0), turned(20), turned(-35), turned(20, distance=0.0)]))
    assert angles == pytest.approx([0, 20, 35, 20], abs=1e-6)
    # The sign of the canonical z axis doesn't matter.
    flipped = turned(20)
    flipped[:3, 2] *= -1
    assert cues.head_angle(flipped[None]) == pytest.approx([20])


def test_body_displacement_uses_upper_body_seen_in_both_frames():
    pose = np.zeros((4, POSE_DIM))
    kp = pose.reshape(4, 8, 4)
    kp[:, :, 3] = 0.9                         # all visible
    kp[1, :6, 0] += 0.1                       # frame 1: upper body moves right by 0.1
    kp[2, :6, 0] += 0.1
    kp[2, 6:, 0] += 0.5                       # frame 2: hips move, upper body doesn't
    kp[3, :, :] = np.nan                      # frame 3: no pose
    out = cues.body_displacement(pose, SQUARE)
    assert np.isnan(out[0]) and np.isnan(out[3])
    assert out[1] == pytest.approx(0.1) and out[2] == pytest.approx(0.0)
    # A keypoint hidden in either frame is left out.
    kp[1, 0, 3] = 0.1
    kp[1, 0, 0] += 5.0
    assert cues.body_displacement(pose, SQUARE)[1] == pytest.approx(0.1)


def test_face_loss_onset():
    face_found = np.array([1, 1, 0, 0, 1, 1, 1, 0, 1], dtype=bool)
    valid = np.array([1, 1, 0, 0, 1, 0, 1, 0, 1], dtype=bool)
    onset = cues.face_loss_onset(face_found, valid)
    assert np.flatnonzero(onset).tolist() == [1, 4, 6, 8]


def test_sustained_needs_half_a_second_of_consecutive_valid_frames():
    fps = 30.0
    n = 20
    scan_pos = np.arange(n)
    frame_idx = scan_pos * SCAN_STEP
    below = np.zeros(n, dtype=bool)
    below[0:8] = True      # 8 scanned frames = 16 video frames = 0.53 s: counts
    below[10:17] = True    # 7 scanned frames = 14 video frames = 0.47 s: a blink
    flags = cues.sustained(below, scan_pos, frame_idx, fps)
    assert flags[:8].all() and not flags[8:].any()
    # A gap in the valid frames breaks a run.
    gap = scan_pos.copy()
    gap[4:] += 1
    assert not cues.sustained(below, gap, gap * SCAN_STEP, fps)[:8].any()


def test_scanned_frames_of_clips_stored_above_30_fps_are_a_fifteenth_of_a_second_apart():
    first = lambda fps, n: list(itertools.islice(scan_targets(fps), n))   # noqa: E731
    # At 30 fps or less, or with no rate in the file: every second stored frame.
    for fps in (30.0, 29.97, 15.0, 8.0, 0.0):
        assert first(fps, 4) == [0, 2, 4, 6]
    # Above 30 fps: the stored frame shown at each 2/30 s.
    assert first(1000.0, 5) == [0, 66, 133, 200, 266]
    assert first(250.0, 5) == [0, 16, 33, 50, 66]
    assert first(60000 / 1001, 4) == [0, 3, 7, 11]          # 59.94 fps
    assert first(100 / 3, 4) == [0, 2, 4, 6]                # 33.3 fps: still 1/15 s apart in time
    assert first(100 / 3, 11)[-1] == 22                     # ...and a stored frame is skipped by the 10th
    assert read_rate(1000.0) == 30 and read_rate(25.0) == 25.0


def test_sustained_at_1000_fps_counts_seconds_not_stored_frames():
    fps = 1000.0
    frame_idx = np.array(list(itertools.islice(scan_targets(fps), 20)))
    scan_pos = np.arange(20)
    below = np.zeros(20, dtype=bool)
    below[0:8] = True      # 8 scanned frames read at 30 fps = 0.53 s: counts
    below[10:17] = True    # 7 scanned frames = 0.47 s: a blink
    flags = cues.sustained(below, scan_pos, frame_idx, fps)
    assert flags[:8].all() and not flags[8:].any()


def test_thresholds_and_flags():
    rng = np.random.default_rng(0)
    values = {"gaze_offset": rng.uniform(0, 1, 1000), "head_angle": rng.uniform(0, 40, 1000),
              "eye_opening": rng.uniform(0, 1, 1000), "body_displacement": np.r_[rng.uniform(0, 1, 990),
                                                                                  [np.nan] * 10]}
    limits = cues.thresholds(values)
    assert limits["gaze_away"] == pytest.approx(np.quantile(values["gaze_offset"], 0.95))
    assert limits["eyes_closed"] == pytest.approx(np.quantile(values["eye_opening"], 0.05))
    assert limits["body_movement"] == pytest.approx(np.quantile(values["body_displacement"][:990], 0.95))
    n = 12
    clip = {"frame_idx": np.arange(n) * SCAN_STEP, "scan_pos": np.arange(n),
            "gaze_offset": np.r_[[0.99], np.zeros(n - 1)], "head_angle": np.zeros(n),
            "eye_opening": np.r_[np.full(8, 0.0), np.full(n - 8, 0.5)],
            "body_displacement": np.r_[[np.nan], np.zeros(n - 1)],
            "face_loss_onset": np.zeros(n, dtype=bool)}
    flags = cues.clip_flags(clip, limits, fps=30.0)
    assert flags["gaze_away"].tolist() == [True] + [False] * (n - 1)
    assert flags["eyes_closed"][:8].all() and not flags["eyes_closed"][8:].any()
    assert flags["eyes_below"][:8].all()
    assert not flags["body_movement"].any()          # NaN is not movement


def test_clip_values_on_a_synthetic_first_pass():
    from datasets import Clip
    from synthetic import SyntheticBackend

    clip = Clip("engagenet", "train", "c1", "p1", 3)
    p1 = SyntheticBackend({}, "pass1").first_pass(clip)
    values = cues.clip_values(p1)
    n_valid = int(p1["valid"].sum())
    assert all(len(v) == n_valid for v in values.values())
    assert (values["frame_idx"] == p1["scanned_idx"][p1["valid"]]).all()
    assert np.nanmax(values["head_angle"]) < 90
