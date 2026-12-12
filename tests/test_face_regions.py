"""Tests of the face regions grayed out for Section 4.6.11 (feature_extraction.region_masks)."""

import numpy as np
import pytest

from feature_extraction import FACE_OVAL, N_LANDMARKS, OCCLUSION_REGIONS, REGION_POLYGONS, landmark_box

cv2 = pytest.importorskip("cv2")


def made_up_face():
    """Normalized landmarks: the face oval as a circle, eyes, brows and mouth inside it."""
    lm = np.full((N_LANDMARKS, 2), 0.5)
    t = np.linspace(0, 2 * np.pi, len(FACE_OVAL), endpoint=False)
    lm[list(FACE_OVAL)] = np.c_[0.5 + 0.3 * np.cos(t), 0.5 + 0.3 * np.sin(t)]

    def ring(indices, cx, cy, rx, ry):
        a = np.linspace(0, 2 * np.pi, len(indices), endpoint=False)
        lm[list(indices)] = np.c_[cx + rx * np.cos(a), cy + ry * np.sin(a)]

    for polygon, cx in zip(REGION_POLYGONS["eyes"], (0.4, 0.6)):
        ring(polygon, cx, 0.45, 0.05, 0.02)
    for polygon, cx in zip(REGION_POLYGONS["eyebrows"], (0.4, 0.6)):
        ring(polygon, cx, 0.38, 0.06, 0.01)
    ring(REGION_POLYGONS["mouth"][0], 0.5, 0.65, 0.08, 0.03)
    return lm


def test_regions_are_disjoint_and_rest_is_the_face_minus_the_others():
    from feature_extraction import region_masks

    lm = made_up_face()
    width, height = 640, 480
    box = landmark_box(lm, width, height)
    masks = region_masks(lm, box, width, height)
    assert list(masks) == list(OCCLUSION_REGIONS)
    shape = (box[3] - box[1], box[2] - box[0])
    for name in OCCLUSION_REGIONS:
        assert masks[name].shape == shape and masks[name].any(), name
    stacked = np.stack([masks[n] for n in OCCLUSION_REGIONS]).astype(int)
    assert stacked.sum(axis=0).max() == 1, "regions overlap"
    # The eyes lie where they were placed: around (0.4, 0.45) and (0.6, 0.45).
    y = int(0.45 * height) - box[1]
    for cx in (0.4, 0.6):
        assert masks["eyes"][y, int(cx * width) - box[0]]
    assert masks["mouth"][int(0.65 * height) - box[1], int(0.5 * width) - box[0]]
    # The rest covers most of the face.
    assert masks["rest"].sum() > 3 * (masks["eyes"].sum() + masks["mouth"].sum())
