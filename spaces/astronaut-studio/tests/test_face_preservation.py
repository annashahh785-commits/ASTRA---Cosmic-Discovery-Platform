"""Tests for original-face compositing and face-input validation."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from face_preservation import (
    FACE_OVAL_INDICES,
    build_face_mask,
    composite_original_face,
    validate_single_face,
)


def make_landmarks():
    points = [SimpleNamespace(x=0.5, y=0.5) for _ in range(max(FACE_OVAL_INDICES) + 1)]
    count = len(FACE_OVAL_INDICES)
    for position, index in enumerate(FACE_OVAL_INDICES):
        angle = (2 * 3.141592653589793 * position) / count
        points[index] = SimpleNamespace(
            x=0.5 + 0.22 * __import__("math").cos(angle),
            y=0.5 + 0.32 * __import__("math").sin(angle),
        )
    return points


def test_face_mask_covers_face_center_and_not_image_corner():
    mask = build_face_mask((256, 256), make_landmarks())
    assert mask.getpixel((128, 128)) > 240
    assert mask.getpixel((0, 0)) == 0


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
