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
    assert "IDENTITY IS THE HIGHEST VISUAL PRIORITY" in prompt
    assert "one and the same real person" in prompt
    assert "second image" in prompt
    assert "Do not paste, cut out, overlay" in prompt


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

    identity_reference = object()
    result = run_image_edit(
        fake_pipeline, source, "Mars Explorer",
        identity_reference=identity_reference,
    )
    assert result is generated
    assert calls["image"] == [source, identity_reference]
    assert "Mars surface explorer" in calls["prompt"]
    assert calls["num_inference_steps"] == 4
    assert calls["guidance_scale"] == 1.0


def test_image_edit_rejects_empty_model_output():
    def fake_pipeline(**kwargs):
        return SimpleNamespace(images=[])

    with pytest.raises(RuntimeError, match="no generated image"):
        run_image_edit(fake_pipeline, object(), "Classic Astronaut")


def test_image_edit_keeps_single_reference_when_no_identity_crop_is_supplied():
    source = object()
    calls = {}

    def fake_pipeline(**kwargs):
        calls.update(kwargs)
        return SimpleNamespace(images=[object()])

    run_image_edit(fake_pipeline, source, "Classic Astronaut")
    assert calls["image"] is source
    assert "second reference" not in calls["prompt"]



def test_generated_prompt_requires_a_coherent_whole_image():
    prompt = build_prompt("Classic Astronaut")
    assert "face, hair, neck, clothing, lighting" in prompt
    assert "one coherent generative pass" in prompt
