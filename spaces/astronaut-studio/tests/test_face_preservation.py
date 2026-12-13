"""Tests for face/head compositing, alignment and input validation."""
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from image_utils import MAX_SIDE, MIN_SIDE, prepare_image
from face_preservation import (
    build_identity_reference,
    FACE_OVAL_INDICES,
    build_face_mask,
    build_head_mask,
    composite_original_face,
    composite_original_head,
    estimate_similarity_transform,
    validate_single_face,
)


def make_landmarks(dx=0.0, dy=0.0):
    points = [SimpleNamespace(x=0.5 + dx, y=0.5 + dy) for _ in range(468)]
    count = len(FACE_OVAL_INDICES)
    for position, index in enumerate(FACE_OVAL_INDICES):
        angle = (2 * math.pi * position) / count
        points[index] = SimpleNamespace(
            x=0.5 + dx + 0.22 * math.cos(angle),
            y=0.5 + dy + 0.32 * math.sin(angle),
        )
    anchors = {
        33: (0.39, 0.42), 133: (0.45, 0.42),
        362: (0.55, 0.42), 263: (0.61, 0.42),
        1: (0.50, 0.55), 61: (0.43, 0.65),
        291: (0.57, 0.65), 152: (0.50, 0.80),
    }
    for index, (x, y) in anchors.items():
        points[index] = SimpleNamespace(x=x + dx, y=y + dy)
    return points


def test_face_mask_covers_face_center_and_not_image_corner():
    mask = build_face_mask((256, 256), make_landmarks())
    assert mask.getpixel((128, 128)) > 240
    assert mask.getpixel((0, 0)) == 0


def test_head_mask_extends_above_face_to_cover_hair_region():
    mask = build_head_mask((256, 256), make_landmarks())
    assert mask.getpixel((128, 35)) > 200
    assert mask.getpixel((0, 0)) == 0


def test_similarity_transform_is_identity_for_matching_landmarks():
    landmarks = make_landmarks()
    matrix = estimate_similarity_transform((256, 256), landmarks, (256, 256), landmarks)
    assert np.allclose(matrix, np.eye(3), atol=1e-6)


def test_similarity_transform_tracks_generated_face_translation():
    source = make_landmarks()
    target = make_landmarks(dx=0.04, dy=0.02)
    matrix = estimate_similarity_transform((256, 256), source, (256, 256), target)
    source_anchor = np.array([128.0, 128.0, 1.0])
    mapped = matrix @ source_anchor
    assert mapped[0] == pytest.approx(138.2, abs=1.0)
    assert mapped[1] == pytest.approx(133.1, abs=1.0)



def test_identity_reference_is_a_square_closeup():
    image = Image.new("RGB", (256, 256), (120, 140, 160))
    reference = build_identity_reference(image, make_landmarks())
    assert reference.size == (512, 512)
    assert reference.mode == "RGB"

def test_head_composite_restores_original_head_and_keeps_background():
    original = Image.new("RGB", (256, 256), (255, 0, 0))
    generated = Image.new("RGB", (256, 256), (0, 0, 255))
    result = composite_original_head(
        original, generated, make_landmarks(), make_landmarks()
    )
    assert result.getpixel((128, 128)) == (255, 0, 0)
    assert result.getpixel((128, 35))[0] > 200
    assert result.getpixel((0, 0)) == (0, 0, 255)


def test_composite_restores_original_face_pixels():
    original = Image.new("RGB", (256, 256), (255, 0, 0))
    generated = Image.new("RGB", (256, 256), (0, 0, 255))
    result = composite_original_face(original, generated, make_landmarks())
    assert result.getpixel((128, 128)) == (255, 0, 0)
    assert result.getpixel((0, 0)) == (0, 0, 255)


def test_composite_fits_generated_image_to_original_dimensions():
    original = Image.new("RGB", (256, 256), (255, 0, 0))
    generated = Image.new("RGB", (128, 128), (0, 0, 255))
    result = composite_original_face(original, generated, make_landmarks())
    assert result.size == original.size


def test_face_detection_requires_one_face():
    face = make_landmarks()
    assert validate_single_face([face]) is face
    with pytest.raises(ValueError, match="couldn't detect"):
        validate_single_face([])
    with pytest.raises(ValueError, match="only one visible person"):
        validate_single_face([face, face])


def test_upload_preprocessing_normalises_mode_and_dimensions():
    source = Image.new("RGBA", (321, 257), (20, 40, 60, 128))
    result = prepare_image(source)
    assert result.mode == "RGB"
    assert result.width % 16 == 0
    assert result.height % 16 == 0
    assert result.width <= MAX_SIDE
    assert result.height <= MAX_SIDE


def test_upload_preprocessing_rejects_non_image_input():
    with pytest.raises(ValueError, match="Upload a JPG"):
        prepare_image(None)


@pytest.mark.parametrize("size", [(32, 256), (256, 48)])
def test_upload_preprocessing_rejects_too_small_images(size):
    with pytest.raises(ValueError, match="at least 64"):
        prepare_image(Image.new("RGB", size))


def test_upload_preprocessing_rejects_oversized_images():
    with pytest.raises(ValueError, match="20 megapixels"):
        prepare_image(Image.new("RGB", (5000, 5000)))


def test_upload_preprocessing_preserves_landscape_orientation():
    result = prepare_image(Image.new("RGB", (640, 480)))
    assert result.size == (640, 480)


def test_upload_preprocessing_keeps_minimum_dimension_for_non_aligned_sizes():
    result = prepare_image(Image.new("RGB", (65, 80)))
    assert result.width >= MIN_SIDE
    assert result.height >= MIN_SIDE
