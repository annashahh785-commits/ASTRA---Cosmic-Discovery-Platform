"""Tests for fixed Astronaut Studio prompts and inference contract."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio_logic import STYLE_PROMPTS, build_prompt, run_image_edit


@pytest.mark.parametrize("style", list(STYLE_PROMPTS))
def test_every_style_builds_an_identity_first_prompt(style):
    prompt = build_prompt(style)
    assert STYLE_PROMPTS[style] in prompt
    assert "IDENTITY PRESERVATION IS THE HIGHEST PRIORITY" in prompt
    assert "same person's facial identity" in prompt


def test_unknown_style_is_rejected():
    with pytest.raises(ValueError, match="available astronaut missions"):
        build_prompt("Unrestricted prompt")


def test_image_edit_uses_reference_image_and_fixed_inference_settings():
    source = object()
    generated = object()
    calls = {}

    def fake_pipeline(**kwargs):
        calls.update(kwargs)
        return SimpleNamespace(images=[generated])

    result = run_image_edit(fake_pipeline, source, "Mars Explorer")
    assert result is generated
    assert calls["image"] is source
    assert "Mars surface explorer" in calls["prompt"]
    assert calls["num_inference_steps"] == 4
    assert calls["guidance_scale"] == 1.0


def test_image_edit_rejects_empty_model_output():
    def fake_pipeline(**kwargs):
        return SimpleNamespace(images=[])

    with pytest.raises(RuntimeError, match="no generated image"):
        run_image_edit(fake_pipeline, object(), "Classic Astronaut")
