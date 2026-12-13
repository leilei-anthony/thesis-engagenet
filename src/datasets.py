"""Clip lists, labels and participants of each dataset (manuscript Section 4.2).

Each adapter returns the clips of one split as ``Clip`` records. Only label files and
folder listings are read here; no video is opened.

* EngageNet: label files with columns ``chunk`` and ``label``; SNP clips are removed.
  The participant is the first two ``_`` parts of the clip name (``subject_105``).
* DAiSEE: the clips listed in ``DataSet/<Split>.txt`` that also have a label in
  ``Labels/<Split>Labels.csv``. ``TestLabels.csv`` repeats the validation clips, so the
  intersection matters. Files are a mix of .avi and .mp4, so clips are matched by
  stem. The participant is the participant folder the clip sits in.
* synthetic: made-up clips for testing the pipeline without reading any real clip.
"""

import hashlib
import os
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SPLITS = ("train", "validation", "test")
SPLIT_FOLDER = {"train": "Train", "validation": "Validation", "test": "Test"}
VIDEO_EXTENSIONS = (".mp4", ".avi", ".mov", ".mkv", ".webm")

LABEL_MAP = {"Not-Engaged": 0, "Barely-engaged": 1, "Engaged": 2, "Highly-Engaged": 3}
SNP_LABEL = "SNP(Subject Not Present)"
POSITIVE_LEVEL = 3   # Highly-Engaged (level 3) against levels 0-2


@dataclass(frozen=True)
class Clip:
    dataset: str
    split: str
    clip_id: str
    participant: str
    level: int
    video: str = None   # absolute path, or None when the video is missing

    @property
    def y(self):
        return int(self.level >= POSITIVE_LEVEL)

    def as_dict(self):
        return asdict(self)


def resolve_path(path, repo_root):
    path = Path(path).expanduser()
    return path if path.is_absolute() else Path(repo_root) / path


def _video_index(root):
    """File name and stem -> paths, for every video under ``root``."""
    by_name, by_stem = {}, {}
    root = Path(root)
    if not root.exists():
        return by_name, by_stem
    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            if Path(name).suffix.lower() in VIDEO_EXTENSIONS:
                path = Path(dirpath) / name
                by_name.setdefault(name, []).append(path)
                by_stem.setdefault(Path(name).stem, []).append(path)
    return by_name, by_stem


def _pick(paths, split):
    """When a name occurs more than once, prefer the copy inside the split's folder."""
    if not paths:
        return None
    if len(paths) > 1:
        folder = SPLIT_FOLDER[split].lower()
        inside = [p for p in paths if folder in [part.lower() for part in p.parts]]
        if len(inside) == 1:
            return inside[0]
        raise ValueError(f"Ambiguous video files: {[str(p) for p in paths]}")
    return paths[0]


# --------------------------------------------------------------------------------------
# EngageNet
# --------------------------------------------------------------------------------------

def engagenet_participant(clip_id):
    return "_".join(Path(clip_id).stem.split("_")[:2])


def _read_table(path):
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path)
    return pd.read_csv(path)


def engagenet_clips(name, cfg, repo_root, split):
    labels = _read_table(resolve_path(cfg["labels"][split], repo_root))
    labels.columns = [str(c).strip() for c in labels.columns]
    labels["label"] = labels["label"].astype(str).str.strip()
    labels = labels[labels["label"] != SNP_LABEL]
    unknown = sorted(set(labels["label"]) - set(LABEL_MAP))
    if unknown:
        raise ValueError(f"{name} {split}: unknown labels {unknown}")
    by_name, by_stem = _video_index(resolve_path(cfg["videos"], repo_root))
    clips = []
    for chunk, label in zip(labels["chunk"].astype(str).str.strip(), labels["label"]):
        paths = by_name.get(chunk) or by_stem.get(Path(chunk).stem) or []
        video = _pick(paths, split)
        clips.append(Clip(name, split, chunk, engagenet_participant(chunk), LABEL_MAP[label],
                          str(video) if video else None))
    return clips


# --------------------------------------------------------------------------------------
# DAiSEE
# --------------------------------------------------------------------------------------

def daisee_clips(name, cfg, repo_root, split):
    root = resolve_path(cfg["root"], repo_root)
    folder = SPLIT_FOLDER[split]
    listed = [line.strip() for line in (root / "DataSet" / f"{folder}.txt").read_text().splitlines()
              if line.strip()]
    labels = pd.read_csv(root / "Labels" / f"{folder}Labels.csv")
    labels.columns = [str(c).strip() for c in labels.columns]
    level_by_stem = {Path(str(c).strip()).stem: int(e)
                     for c, e in zip(labels["ClipID"], labels["Engagement"])}
    _, by_stem = _video_index(root / "DataSet" / folder)
    clips = []
    for entry in listed:
        stem = Path(entry).stem
        if stem not in level_by_stem:
            continue  # unlabeled clips are not part of the dataset (Table 4.3)
        video = _pick(by_stem.get(stem, []), split)
        if video is not None:
            participant = video.parent.parent.name   # DataSet/<Split>/<participant>/<clip>/<file>
        else:
            participant = stem[:6]   # clip ids start with the participant's 6-digit id
        clips.append(Clip(name, split, stem, participant, level_by_stem[stem],
                          str(video) if video else None))
    return clips


# --------------------------------------------------------------------------------------
# Synthetic
# --------------------------------------------------------------------------------------

def synthetic_clips(name, cfg, repo_root, split):  # noqa: ARG001
    """Made-up clips: ``participants`` per split, ``clips_per_participant`` each. Each
    participant has their own share of Highly-Engaged clips.

    ``id_style: daisee`` gives DAiSEE-like ids made only of digits: a 6-digit
    participant id starting with 0 and a 10-digit clip id that begins with it. Any
    code that reads them back as numbers then loses the leading 0 and fails loudly."""
    n_participants = int(cfg.get("participants", {}).get(split, 6))
    per_participant = int(cfg.get("clips_per_participant", 6))
    numeric = cfg.get("id_style") == "daisee"
    seed = int(hashlib.sha256(f"{name}/{split}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    clips = []
    for p in range(n_participants):
        if numeric:
            participant = f"0{SPLITS.index(split) + 1}{p:04d}"
        else:
            participant = f"{split[:2]}{p:03d}"
        p_positive = rng.uniform(0.25, 0.75)
        for c in range(per_participant):
            positive = rng.random() < p_positive
            level = 3 if positive else int(rng.integers(0, 3))
            clip_id = f"{participant}{c:04d}" if numeric else f"syn_{name}_{participant}_{c:03d}"
            missing = rng.random() < float(cfg.get("missing_video_rate", 0.0))
            clips.append(Clip(name, split, clip_id, participant, level,
                              None if missing else f"synthetic://{clip_id}"))
    return clips


ADAPTERS = {"engagenet": engagenet_clips, "daisee": daisee_clips, "synthetic": synthetic_clips}


def take_subset(clips, subset, split):
    """For smoke tests only: the first ``subset["participants"][split]`` participants by
    sorted id among those with at least one video, and the first
    ``subset["clips_per_participant"]`` clips with a video of each, by sorted id."""
    with_video = sorted((c for c in clips if c.video is not None), key=lambda c: c.clip_id)
    chosen = sorted({c.participant for c in with_video})[: int(subset["participants"][split])]
    per = int(subset.get("clips_per_participant", len(with_video)))
    out = []
    for participant in chosen:
        out += [c for c in with_video if c.participant == participant][:per]
    return out


def list_clips(name, cfg, repo_root, split):
    clips = ADAPTERS[cfg["adapter"]](name, cfg, repo_root, split)
    ids = [c.clip_id for c in clips]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{name} {split}: duplicate clip ids")
    if cfg.get("subset"):
        clips = take_subset(clips, cfg["subset"], split)
    return sorted(clips, key=lambda c: c.clip_id)


def all_clips(name, cfg, repo_root):
    return {split: list_clips(name, cfg, repo_root, split) for split in SPLITS}


def check_participants_disjoint(clips_by_split):
    seen = {}
    for split, clips in clips_by_split.items():
        for participant in {c.participant for c in clips}:
            if participant in seen and seen[participant] != split:
                raise ValueError(f"Participant {participant} is in {seen[participant]} and {split}")
            seen[participant] = split


def fingerprint(name, cfg, repo_root, clips_by_split):
    """Label-file hashes and the size of every video, so a resume can tell whether the
    data changed. Videos are not read."""
    digest = hashlib.sha256()
    label_files = []
    if cfg["adapter"] == "engagenet":
        label_files = [resolve_path(cfg["labels"][s], repo_root) for s in SPLITS]
    elif cfg["adapter"] == "daisee":
        root = resolve_path(cfg["root"], repo_root)
        label_files = [root / "Labels" / f"{SPLIT_FOLDER[s]}Labels.csv" for s in SPLITS]
        label_files += [root / "DataSet" / f"{SPLIT_FOLDER[s]}.txt" for s in SPLITS]
    for path in label_files:
        digest.update(path.name.encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    for split in SPLITS:
        for clip in clips_by_split[split]:
            size = os.path.getsize(clip.video) if clip.video and os.path.exists(clip.video) else -1
            digest.update(f"{split}|{clip.clip_id}|{clip.level}|{clip.participant}|{size}\n".encode())
    return digest.hexdigest()
