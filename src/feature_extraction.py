"""The two extraction passes (manuscript Section 4.3), with MediaPipe and EmotiEffNet-B0.

First pass, per clip: every second frame is read, resized so its longer side is at
most 640 pixels, and passed to the Pose Landmarker (lite) and the Face Landmarker. A
clip stored at more than 30 fps is first read at 30 fps: read frame j is the stored frame
shown at time j / 30 s (some EngageNet clips are stored at 250 or 1,000 fps, mostly as
near-copies of each frame). So a scanned frame stands for 1/15 s in every clip stored at
30 fps or more. Frame indices stay those of the stored video throughout. For
every scanned frame it records whether a face was found, the 32 pose values, whether
the frame is valid, and a hash of the full-resolution frame. For valid frames it keeps
the 2-D landmarks (for the content-based rules and the learned selector) and the
face's transformation matrix.

Second pass, per clip: only the selected frames are decoded again, sequentially (no
seeking), and each is checked against its first-pass hash.
* MediaPipe arm: the Face Landmarker at full resolution gives 52 blendshape scores and
  478 x (x, y, z) landmark values. The 32 pose values come from the first pass.
* Learned arm: the frame is cropped to the box around its first-pass landmarks, scaled
  to full resolution, with no margin, and passed to EmotiEffNet-B0, whose
  pre-classification layer gives 1,280 values. The library resizes the crop to
  224 x 224.
* For later checks: the same crop in grayscale at 48 x 48 (Section 4.6.10), and, for
  test clips, the embedding of the crop with one region grayed out: the eyes, the
  eyebrows, the mouth, or the rest of the face (Section 4.6.11).
Neither arm removes the background. No image is written to disk except the 48 x 48
grayscale crops, which are kept under the same restrictions as the landmarks.

The real backend refuses to start unless the config names the ethics approval.

Heavy libraries (cv2, mediapipe, emotiefflib) are imported only when a backend is
created, inside the worker processes.
"""

import hashlib
import time
import urllib.request
from fractions import Fraction
from pathlib import Path

import numpy as np

SCAN_STEP = 2
READ_FPS = 30            # clips stored faster are read at this rate
MAX_SCAN_SIDE = 640
N_LANDMARKS = 478
POSE_INDICES = (11, 12, 13, 14, 15, 16, 23, 24)
POSE_NAMES = ("LEFT_SHOULDER", "RIGHT_SHOULDER", "LEFT_ELBOW", "RIGHT_ELBOW", "LEFT_WRIST",
              "RIGHT_WRIST", "LEFT_HIP", "RIGHT_HIP")
VISIBILITY_THRESHOLD = 0.5
NOSE_LANDMARK = 5

# MediaPipe's 52 blendshape categories, in the order the Face Landmarker returns them.
BLENDSHAPE_NAMES = (
    "_neutral", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft",
    "browOuterUpRight", "cheekPuff", "cheekSquintLeft", "cheekSquintRight", "eyeBlinkLeft",
    "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight", "eyeLookInLeft", "eyeLookInRight",
    "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight", "eyeSquintLeft",
    "eyeSquintRight", "eyeWideLeft", "eyeWideRight", "jawForward", "jawLeft", "jawOpen",
    "jawRight", "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft",
    "mouthFrownRight", "mouthFunnel", "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight",
    "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRight", "mouthRollLower",
    "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft", "mouthSmileRight",
    "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight",
    "noseSneerLeft", "noseSneerRight",
)
LANDMARK_NAMES = tuple(f"FLM_{axis}_{i}" for i in range(N_LANDMARKS) for axis in "xyz")
POSE_FEATURE_NAMES = tuple(f"MP_{name}_{c}" for name in POSE_NAMES for c in "xyzv")
FILL_INDICATORS = ("pose_filled", "face_filled")

FACE_DIM = len(BLENDSHAPE_NAMES) + len(LANDMARK_NAMES)       # 1,486, from the second pass
POSE_DIM = len(POSE_FEATURE_NAMES)                           # 32, from the first pass
RAW_DIM = FACE_DIM + POSE_DIM                                # 1,518
# The MediaPipe arm's frame vector: 52 blendshapes, 1,434 landmark values, 32 pose
# values, and the two fill indicators (Section 4.3): 1,520.
FEATURE_NAMES = (tuple(f"AU_{n}" for n in BLENDSHAPE_NAMES) + LANDMARK_NAMES
                 + POSE_FEATURE_NAMES + FILL_INDICATORS)
MEDIAPIPE_DIM = len(FEATURE_NAMES)
LEARNED_DIM = 1280
CROP_SIZE = 48

# Regions grayed out before the learned arm's network (Section 4.6.11), as MediaPipe
# face-mesh indices: each region is one or two polygons (left and right), filled as their
# convex hulls. "rest" is the face oval minus the other three regions.
REGION_POLYGONS = {
    "eyes": ((33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246),
             (263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466)),
    "eyebrows": ((46, 53, 52, 65, 55, 70, 63, 105, 66, 107),
                 (276, 283, 282, 295, 285, 300, 293, 334, 296, 336)),
    "mouth": ((61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37,
               39, 40, 185),),
}
FACE_OVAL = (10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400,
             377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109)
OCCLUSION_REGIONS = ("eyes", "eyebrows", "mouth", "rest")
OCCLUSION_GRAY = 128

assert len(BLENDSHAPE_NAMES) == 52 and len(set(BLENDSHAPE_NAMES)) == 52
assert MEDIAPIPE_DIM == 1520 and len(set(FEATURE_NAMES)) == MEDIAPIPE_DIM

FACE_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                  "face_landmarker/float16/1/face_landmarker.task")
POSE_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
                  "pose_landmarker_lite/float16/1/pose_landmarker_lite.task")


REPO_ROOT = Path(__file__).resolve().parents[1]


def model_path(config, key):
    """A model file named in the config: relative paths are from the repository. The
    config itself keeps the path as written, so moving the repository doesn't change
    the config's hash."""
    path = Path(config["models"][key])
    return path if path.is_absolute() else REPO_ROOT / path


def require_ethics_approval(config):
    approval = str(config.get("ethics_approval") or "").strip()
    if not approval:
        raise RuntimeError("The config has no ethics_approval, so no real clip is read. Add the "
                           "approval reference (committee, protocol number, date) to the config.")
    return approval


class VideoError(RuntimeError):
    pass


class HashMismatch(RuntimeError):
    pass


def frame_hash(frame):
    """64-bit hash of a decoded full-resolution frame."""
    return int.from_bytes(hashlib.blake2b(frame.tobytes(), digest_size=8).digest(), "little")


def read_rate(fps):
    """The rate a clip is read at: its stored rate, or READ_FPS if it is stored faster.
    A clip whose file gives no rate (0) is read frame by frame."""
    return min(fps, READ_FPS) if fps > 0 else fps


def scan_targets(fps):
    """The stored frame indices pass 1 scans, in order, without end: every SCAN_STEP-th
    frame read. A clip stored at READ_FPS or less is read frame by frame, so these are
    0, 2, 4, ... A clip stored faster is read at READ_FPS. Read frame j is the stored
    frame shown at time j / READ_FPS, which is stored frame floor(j * fps / READ_FPS) since
    the stored rate is constant. The rate is taken as an exact fraction (59.94 fps is
    60000/1001), so the indices are exact."""
    if not fps > READ_FPS:
        m = 0
        while True:
            yield m * SCAN_STEP
            m += 1
    rate = Fraction(fps).limit_denominator(1001)
    j = 0
    while True:
        yield (j * rate.numerator) // (READ_FPS * rate.denominator)
        j += SCAN_STEP


def ensure_mediapipe_models(face_path, pose_path):
    """Downloads the two MediaPipe model files if they are missing (no clip is read)."""
    for path, url in ((Path(face_path), FACE_MODEL_URL), (Path(pose_path), POSE_MODEL_URL)):
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".download")
            urllib.request.urlretrieve(url, tmp)
            tmp.replace(path)


def is_frame_valid(face_found, pose_landmarks, nose_x):
    """A face is found, and, if a body pose is found too, the shoulders are both visible
    or both not visible, and when both are visible the nose lies between them."""
    if not face_found:
        return False
    if pose_landmarks is None:
        return True
    left, right = pose_landmarks[11], pose_landmarks[12]
    left_visible = left.visibility > VISIBILITY_THRESHOLD
    right_visible = right.visibility > VISIBILITY_THRESHOLD
    if left_visible != right_visible:
        return False
    if left_visible and right_visible:
        return right.x < nose_x < left.x
    return True


def region_masks(landmarks_xy, box, width, height):
    """Boolean masks over a crop, one per region of OCCLUSION_REGIONS. landmarks_xy:
    normalized first-pass landmarks [478, 2]; box: the crop's (x0, y0, x1, y1) in the
    full-resolution frame of size width x height."""
    import cv2

    x0, y0, x1, y1 = box
    points = landmarks_xy * np.array([width, height]) - np.array([x0, y0])
    shape = (y1 - y0, x1 - x0)

    def fill(polygons):
        mask = np.zeros(shape, dtype=np.uint8)
        for polygon in polygons:
            hull = cv2.convexHull(np.round(points[list(polygon)]).astype(np.int32))
            cv2.fillConvexPoly(mask, hull, 1)
        return mask.astype(bool)

    masks = {name: fill(polygons) for name, polygons in REGION_POLYGONS.items()}
    masks["rest"] = fill((FACE_OVAL,)) & ~(masks["eyes"] | masks["eyebrows"] | masks["mouth"])
    return masks


def landmark_box(landmarks_xy, width, height):
    """Pixel box (x0, y0, x1, y1) around normalized landmarks, at full resolution, with
    no margin, clipped to the image."""
    xs, ys = landmarks_xy[:, 0] * width, landmarks_xy[:, 1] * height
    x0 = int(np.clip(np.floor(xs.min()), 0, width - 1))
    y0 = int(np.clip(np.floor(ys.min()), 0, height - 1))
    x1 = int(np.clip(np.ceil(xs.max()), x0 + 1, width))
    y1 = int(np.clip(np.ceil(ys.max()), y0 + 1, height))
    return x0, y0, x1, y1


class MediaPipeBackend:
    """Real extraction. Create one per worker process."""

    def __init__(self, config, stage):
        import cv2  # noqa: F401 - imported here so the worker fails early if missing
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        require_ethics_approval(config)
        self.mp = mp
        models = config["models"]
        face_options = vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(model_path(config, "face_landmarker"))),
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
            num_faces=1,
        )
        self.face = vision.FaceLandmarker.create_from_options(face_options)
        self.pose = None
        self.recognizer = None
        if stage == "pass1":
            pose_options = vision.PoseLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(model_path(config, "pose_landmarker"))),
                output_segmentation_masks=False,
            )
            self.pose = vision.PoseLandmarker.create_from_options(pose_options)
        elif stage == "pass2":
            try:
                from emotiefflib.facial_analysis import EmotiEffLibRecognizer
            except ImportError:
                from emotiefflib import EmotiEffLibRecognizer
            self.recognizer = EmotiEffLibRecognizer(
                engine=models.get("emotiefflib_engine", "torch"),
                model_name=models["emotiefflib_model"],
                device=models.get("emotiefflib_device", "cpu"),
            )

    def _image(self, bgr):
        import cv2

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        return rgb, self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)

    def first_pass(self, clip):
        import cv2

        cap = cv2.VideoCapture(clip.video)
        if not cap.isOpened():
            raise VideoError(f"cannot open {clip.video}")
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        scanned, face_found, pose, valid, hashes = [], [], [], [], []
        landmarks, transforms = [], []
        frame_size = None
        start = time.perf_counter()
        targets = scan_targets(fps)
        target = next(targets)
        index = 0
        try:
            while True:
                if index != target:
                    ok, frame = cap.grab(), None
                else:
                    ok, frame = cap.read()
                if not ok:
                    break
                if frame is not None:
                    h, w = frame.shape[:2]
                    frame_size = (h, w)
                    hashes.append(frame_hash(frame))
                    if max(h, w) > MAX_SCAN_SIDE:
                        scale = MAX_SCAN_SIDE / max(h, w)
                        frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
                    _, image = self._image(frame)
                    pose_result = self.pose.detect(image)
                    face_result = self.face.detect(image)
                    pose_lms = pose_result.pose_landmarks[0] if pose_result.pose_landmarks else None
                    has_face = bool(face_result.face_landmarks)
                    values = np.full(POSE_DIM, np.nan, dtype=np.float32)
                    if pose_lms is not None:
                        values = np.array([[pose_lms[i].x, pose_lms[i].y, pose_lms[i].z,
                                            pose_lms[i].visibility] for i in POSE_INDICES],
                                          dtype=np.float32).reshape(-1)
                    nose_x = face_result.face_landmarks[0][NOSE_LANDMARK].x if has_face else None
                    is_valid = is_frame_valid(has_face, pose_lms, nose_x)
                    scanned.append(index)
                    face_found.append(has_face)
                    pose.append(values)
                    valid.append(is_valid)
                    if is_valid:
                        lms = face_result.face_landmarks[0]
                        landmarks.append([[lm.x, lm.y] for lm in lms])
                        matrix = (np.asarray(face_result.facial_transformation_matrixes[0])
                                  if face_result.facial_transformation_matrixes
                                  else np.full((4, 4), np.nan))
                        transforms.append(matrix)
                    target = next(targets)
                index += 1
        finally:
            cap.release()
        if not scanned:
            raise VideoError("no frame could be decoded")
        return {
            "n_frames": np.int64(index),
            "fps": np.float64(fps),
            "read_fps": np.float64(read_rate(fps)),
            "frame_size": np.array(frame_size, dtype=np.int64),
            "scanned_idx": np.array(scanned, dtype=np.int32),
            "face": np.array(face_found, dtype=bool),
            "pose": np.array(pose, dtype=np.float32).reshape(-1, POSE_DIM),
            "valid": np.array(valid, dtype=bool),
            "frame_hash": np.array(hashes, dtype=np.uint64),
            "landmarks": np.array(landmarks, dtype=np.float32).reshape(-1, N_LANDMARKS, 2),
            "transform": np.array(transforms, dtype=np.float32).reshape(-1, 4, 4),
            "seconds": np.float64(time.perf_counter() - start),
        }

    def _face_features(self, image):
        result = self.face.detect(image)
        if not result.face_landmarks:
            return np.full(FACE_DIM, np.nan, dtype=np.float32), False
        names = tuple(c.category_name for c in result.face_blendshapes[0])
        if names != BLENDSHAPE_NAMES:
            raise RuntimeError("MediaPipe returned blendshapes in an unexpected order")
        blendshapes = [c.score for c in result.face_blendshapes[0]]
        coords = [v for lm in result.face_landmarks[0] for v in (lm.x, lm.y, lm.z)]
        return np.array(blendshapes + coords, dtype=np.float32), True

    def _features(self, images):
        """EmotiEffNet's 1,280 values for each image of a list."""
        features = np.asarray(self.recognizer.extract_features(images), dtype=np.float32)
        features = features.reshape(len(images), -1)
        if features.shape[1] != LEARNED_DIM:
            raise RuntimeError(f"EmotiEffNet gave {features.shape[1]} values, expected {LEARNED_DIM}")
        return features

    def second_pass(self, clip, frames, pass1, occlude=False):
        """frames: sorted video frame indices, all valid in the first pass. With
        ``occlude``, also the embeddings with each region grayed out."""
        import cv2

        scan_of = {int(f): i for i, f in enumerate(pass1["scanned_idx"])}
        valid_rank = np.cumsum(pass1["valid"]) - 1
        cap = cv2.VideoCapture(clip.video)
        if not cap.isOpened():
            raise VideoError(f"cannot open {clip.video}")
        m = len(frames)
        out = {
            "frame_idx": np.array(frames, dtype=np.int32),
            "face_features": np.full((m, FACE_DIM), np.nan, dtype=np.float32),
            "face_found": np.zeros(m, dtype=bool),
            "mp_seconds": np.zeros(m),
            "learned": np.zeros((m, LEARNED_DIM), dtype=np.float32),
            "learned_seconds": np.zeros(m),
            "crop_box": np.zeros((m, 4), dtype=np.int32),
            "crop48": np.zeros((m, CROP_SIZE, CROP_SIZE), dtype=np.uint8),
            "occluded_seconds": np.zeros(m),
        }
        if occlude:
            out["learned_occluded"] = np.zeros((m, len(OCCLUSION_REGIONS), LEARNED_DIM), dtype=np.float32)
        targets = list(frames)
        position, index = 0, 0
        try:
            while position < m:
                if not cap.grab():
                    raise VideoError(f"video ended before frame {targets[position]}")
                if index == targets[position]:
                    ok, frame = cap.retrieve()
                    if not ok:
                        raise VideoError(f"cannot decode frame {index}")
                    scan = scan_of[index]
                    if frame_hash(frame) != int(pass1["frame_hash"][scan]):
                        raise HashMismatch(f"frame {index} differs from the first pass")
                    t0 = time.perf_counter()
                    rgb, image = self._image(frame)
                    out["face_features"][position], out["face_found"][position] = self._face_features(image)
                    t1 = time.perf_counter()
                    landmarks_xy = pass1["landmarks"][valid_rank[scan]]
                    h, w = rgb.shape[:2]
                    box = landmark_box(landmarks_xy, w, h)
                    crop = np.ascontiguousarray(rgb[box[1]:box[3], box[0]:box[2]])
                    out["learned"][position] = self._features([crop])[0]
                    t2 = time.perf_counter()
                    out["crop_box"][position] = box
                    out["mp_seconds"][position] = t1 - t0
                    out["learned_seconds"][position] = t2 - t1
                    out["crop48"][position] = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY),
                                                         (CROP_SIZE, CROP_SIZE), interpolation=cv2.INTER_AREA)
                    if occlude:
                        t3 = time.perf_counter()
                        masks = region_masks(landmarks_xy, box, w, h)
                        covered = []
                        for region in OCCLUSION_REGIONS:
                            image = crop.copy()
                            image[masks[region]] = OCCLUSION_GRAY
                            covered.append(image)
                        out["learned_occluded"][position] = self._features(covered)
                        out["occluded_seconds"][position] = time.perf_counter() - t3
                    position += 1
                index += 1
        finally:
            cap.release()
        return out


# Where EmotiEffLib looks for its weights (emotiefflib/utils.py, download_model): a file
# in ~/.emotiefflib, fetched from the main branch of its repository when missing. The
# branch can change, so the file's SHA-256 joins the data fingerprint.
EMOTIEFFLIB_URL = ("https://github.com/sb-ai-lab/EmotiEffLib/blob/main/models/affectnet_emotions/"
                   "{folder}{name}?raw=true")


def emotiefflib_weights(model_name, engine="torch"):
    """The weights file EmotiEffLib will load, downloaded first if missing. The library
    writes its download straight to the final name, and every worker would try at once,
    so the main process fetches it here, under a temporary name, before workers start."""
    name, folder = (model_name + ".pt", "") if engine == "torch" else (model_name + ".onnx", "onnx/")
    path = Path.home() / ".emotiefflib" / name
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(name + ".download")
        urllib.request.urlretrieve(EMOTIEFFLIB_URL.format(folder=folder, name=name), tmp)
        tmp.replace(path)
    return path


def ensure_models(config):
    """Downloads every model file the real backend needs, once, in the main process,
    before any worker starts. Returns {name: SHA-256} for the data fingerprint."""
    face, pose = model_path(config, "face_landmarker"), model_path(config, "pose_landmarker")
    ensure_mediapipe_models(face, pose)
    hashes = {"face_landmarker": file_sha256(face), "pose_landmarker": file_sha256(pose)}
    weights = emotiefflib_weights(config["models"]["emotiefflib_model"],
                                  config["models"].get("emotiefflib_engine", "torch"))
    hashes[f"emotiefflib:{weights.name}"] = file_sha256(weights)
    return hashes


def file_sha256(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def make_backend(config, stage):
    if config.get("backend", "mediapipe") == "synthetic":
        from synthetic import SyntheticBackend

        return SyntheticBackend(config, stage)
    return MediaPipeBackend(config, stage)
