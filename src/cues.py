"""The five visible cues of Section 4.6.8, measured in every valid frame from the outputs
of the first pass only, so that the measurement does not depend on any selection.

    gaze_away        how far the iris centers lie from the eye centers, as a fraction of
                     eye width, averaged over both eyes
    head_turned      degrees between the face's forward axis and the direction to the
                     camera, from the Face Landmarker's transformation matrix
    eyes_closed      eye opening (eyelid distance over eye width, averaged over both
                     eyes) below its threshold for at least half a second of consecutive
                     valid frames
    body_movement    mean displacement of the shoulders, elbows and wrists from the
                     previous scanned frame
    face_loss_onset  a valid frame right before or after a scanned frame with no face

Landmark coordinates are normalized to the image's width and height, so before any
distance is taken they are scaled to one unit, the image's longer side. Thresholds are
the 95th percentile of the training split's valid frames per dataset (the 5th for eye
opening). Every function here is pure: arrays in, arrays out.
"""

import numpy as np

from feature_extraction import POSE_INDICES, SCAN_STEP, VISIBILITY_THRESHOLD, read_rate

CUES = ("gaze_away", "head_turned", "eyes_closed", "body_movement", "face_loss_onset")
VALUES = ("gaze_offset", "head_angle", "eye_opening", "body_displacement")
# The value each thresholded cue is read from, and on which side of its threshold.
THRESHOLDED = {"gaze_away": ("gaze_offset", "above", 0.95),
               "head_turned": ("head_angle", "above", 0.95),
               "eyes_closed": ("eye_opening", "below", 0.05),
               "body_movement": ("body_displacement", "above", 0.95)}
CLOSED_SECONDS = 0.5
DEFAULT_FPS = 30.0

# MediaPipe face mesh indices. "Right" is the participant's right eye.
EYES = ({"corners": (33, 133), "lids": (159, 145), "iris": 468},
        {"corners": (263, 362), "lids": (386, 374), "iris": 473})
# Shoulders, elbows and wrists: the first six of the eight pose keypoints kept.
UPPER_BODY = tuple(range(6))
assert tuple(POSE_INDICES[i] for i in UPPER_BODY) == (11, 12, 13, 14, 15, 16)


def to_square_units(points, frame_size):
    """Normalized (x, y) -> fractions of the image's longer side, so that a distance
    means the same along both axes."""
    h, w = (float(v) for v in frame_size)
    side = max(h, w)
    return np.asarray(points, dtype=np.float64) * np.array([w / side, h / side])


def eye_measures(landmarks, frame_size):
    """Gaze offset and eye opening per frame, from landmarks [n, 478, 2]."""
    pts = to_square_units(landmarks, frame_size)
    gaze, opening = [], []
    for eye in EYES:
        a, b = pts[:, eye["corners"][0]], pts[:, eye["corners"][1]]
        width = np.linalg.norm(a - b, axis=1)
        width = np.where(width > 0, width, np.nan)
        gaze.append(np.linalg.norm(pts[:, eye["iris"]] - (a + b) / 2, axis=1) / width)
        opening.append(np.linalg.norm(pts[:, eye["lids"][0]] - pts[:, eye["lids"][1]], axis=1) / width)
    return np.mean(gaze, axis=0), np.mean(opening, axis=0)


def head_angle(transforms):
    """Degrees between the face's forward axis and the line from the face to the camera,
    from transformation matrices [n, 4, 4] (translation in the last column).

    The forward axis is the image of the canonical face's z axis. The camera sits at the
    origin, so the face-to-camera direction is minus the translation, or the camera's
    axis when the translation is zero. The absolute cosine is used, so the result does
    not depend on which way the canonical z axis points: the Face Landmarker does not
    return faces turned more than 90 degrees."""
    m = np.asarray(transforms, dtype=np.float64)
    forward = m[:, :3, 2]
    to_camera = -m[:, :3, 3]
    norm = np.linalg.norm(to_camera, axis=1)
    to_camera = np.where(norm[:, None] > 0, to_camera, np.array([0.0, 0.0, 1.0]))
    cos = np.abs(np.sum(forward * to_camera, axis=1)) / (
        np.linalg.norm(forward, axis=1) * np.linalg.norm(to_camera, axis=1))
    return np.degrees(np.arccos(np.clip(cos, 0.0, 1.0)))


def body_displacement(pose, frame_size):
    """Per scanned frame: the mean displacement of the shoulders, elbows and wrists that
    are visible both there and in the previous scanned frame. NaN for the first scanned
    frame, and where no such keypoint exists. pose: [n_scanned, 32] as x, y, z,
    visibility per keypoint, NaN without a pose."""
    kp = np.asarray(pose, dtype=np.float64).reshape(len(pose), len(POSE_INDICES), 4)[:, UPPER_BODY]
    xy = to_square_units(kp[:, :, :2], frame_size)
    with np.errstate(invalid="ignore"):
        visible = kp[:, :, 3] > VISIBILITY_THRESHOLD          # False where NaN
    out = np.full(len(pose), np.nan)
    if len(pose) > 1:
        both = visible[1:] & visible[:-1]
        step = np.where(both, np.linalg.norm(xy[1:] - xy[:-1], axis=2), 0.0)
        count = both.sum(axis=1)
        out[1:] = np.where(count > 0, step.sum(axis=1) / np.maximum(count, 1), np.nan)
    return out


def face_loss_onset(face, valid):
    """Per scanned frame: valid, and next to a scanned frame where no face was found."""
    face, valid = np.asarray(face, dtype=bool), np.asarray(valid, dtype=bool)
    near = np.zeros(len(face), dtype=bool)
    near[:-1] |= ~face[1:]
    near[1:] |= ~face[:-1]
    return valid & near


def clip_values(p1):
    """Every cue value for the valid frames of one clip, from its first-pass outputs."""
    valid = np.asarray(p1["valid"], dtype=bool)
    scan_pos = np.flatnonzero(valid)
    frame_size = p1["frame_size"]
    gaze, opening = eye_measures(p1["landmarks"], frame_size)
    return {
        "frame_idx": np.asarray(p1["scanned_idx"])[valid].astype(np.int32),
        "scan_pos": scan_pos.astype(np.int32),
        "gaze_offset": gaze,
        "head_angle": head_angle(p1["transform"]),
        "eye_opening": opening,
        "body_displacement": body_displacement(p1["pose"], frame_size)[valid],
        "face_loss_onset": face_loss_onset(p1["face"], valid)[valid],
    }


def sustained(below, scan_pos, frame_idx, fps, seconds=CLOSED_SECONDS):
    """Marks frames in runs of consecutive valid frames that are all ``below`` and last
    at least ``seconds``. ``frame_idx`` are stored frame indices and ``fps`` the stored
    rate. Each scanned frame stands for SCAN_STEP frames read, which is SCAN_STEP * fps /
    read_rate(fps) stored frames: 2 for a clip stored at 30 fps or less, and about 66.7 for
    one stored at 1,000 fps and read at 30. So a run from stored frame a to b lasts
    (b - a + that) / fps seconds."""
    step = SCAN_STEP * fps / read_rate(fps)     # exactly SCAN_STEP when fps <= READ_FPS
    below = np.asarray(below, dtype=bool)
    flags = np.zeros(len(below), dtype=bool)
    i = 0
    while i < len(below):
        if not below[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(below) and below[j + 1] and scan_pos[j + 1] == scan_pos[j] + 1:
            j += 1
        if (int(frame_idx[j]) - int(frame_idx[i]) + step) / fps >= seconds:
            flags[i:j + 1] = True
        i = j + 1
    return flags


def thresholds(values):
    """Thresholds from the valid frames of the training split. values: name -> 1-D array
    over all those frames. NaN values (no pose) are left out."""
    out = {}
    for cue, (name, _side, q) in THRESHOLDED.items():
        column = np.asarray(values[name], dtype=np.float64)
        column = column[~np.isnan(column)]
        out[cue] = float(np.quantile(column, q)) if len(column) else float("nan")
    return out


def clip_flags(values, limits, fps):
    """Which cues each valid frame of one clip shows. ``eyes_below`` is eye opening
    below its threshold in that frame alone, without the half-second rule, for the
    comparison with what a viewer sees in single frames."""
    with np.errstate(invalid="ignore"):
        flags = {cue: np.asarray(values[name]) > limits[cue]
                 for cue, (name, side, _q) in THRESHOLDED.items() if side == "above"}
        below = np.asarray(values["eye_opening"]) < limits["eyes_closed"]
    flags["eyes_below"] = below
    flags["eyes_closed"] = sustained(below, values["scan_pos"], values["frame_idx"], fps)
    flags["face_loss_onset"] = np.asarray(values["face_loss_onset"], dtype=bool)
    return flags
