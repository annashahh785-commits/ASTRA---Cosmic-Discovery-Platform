"""Tests for privacy-safe Astronaut Studio image preprocessing."""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from image_utils import prepare_image


def test_prepare_image_returns_rgb_and_model_aligned_dimensions():
    source = Image.new("RGBA", (801, 603), (120, 80, 40, 255))
    result = prepare_image(source)
    assert result.mode == "RGB"
    assert result.width % 16 == 0
    assert result.height % 16 == 0
    assert result.width <= 1024
    assert result.height <= 1024


def test_prepare_image_caps_large_dimensions_without_distorting_aspect():
    source = Image.new("RGB", (2400, 1200), "navy")
    result = prepare_image(source)
    assert result.size == (1024, 512)


def test_prepare_image_removes_exif_metadata():
    source = Image.new("RGB", (320, 240), "white")
    source.info["comment"] = "private metadata"
    result = prepare_image(source)
    assert "comment" not in result.info
    assert not result.getexif()


def test_prepare_image_rejects_tiny_images():
    try:
        prepare_image(Image.new("RGB", (32, 32)))
    except ValueError as exc:
        assert "at least 64" in str(exc)
    else:
        raise AssertionError("Tiny image should be rejected")


def test_prepare_image_rejects_non_image_input():
    try:
        prepare_image(None)
    except ValueError as exc:
        assert "Upload a JPG" in str(exc)
    else:
        raise AssertionError("Non-image input should be rejected")
