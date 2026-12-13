"""Static contract tests for the isolated PuLID-to-Diffusers adapter."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "pulid_diffusers.py"
APP = ROOT / "app.py"


def test_native_klein_checkpoint_is_loaded_strictly():
    source = ADAPTER.read_text(encoding="utf-8")
    assert 'PULID_REPO = "Fayens/Pulid-Flux2"' in source
    assert 'PULID_FILENAME = "pulid_flux2_klein_v2.safetensors"' in source
    assert "adapter.load_state_dict(state, strict=True)" in source


def test_adapter_fails_closed_on_hidden_width_mismatch():
    source = ADAPTER.read_text(encoding="utf-8")
    assert "PuLID width mismatch" in source
    assert "Refusing an untrained/random projection" in source
    assert "nn.init.normal_" not in source


def test_diffusers_transformer_injection_is_temporarily_restored():
    source = ADAPTER.read_text(encoding="utf-8")
    assert 'getattr(transformer, "transformer_blocks", None)' in source
    assert 'getattr(transformer, "single_transformer_blocks", None)' in source
    assert "finally:" in source
    assert "block.forward = original" in source


def test_app_extracts_identity_features_and_applies_adapter():
    source = APP.read_text(encoding="utf-8")
    assert "extract_identity_tokens(" in source
    assert "with apply_pulid_to_transformer(" in source
    assert "run_image_edit(" in source


def test_obsolete_face_pixel_compositing_module_is_absent():
    assert not (ROOT / "face_preservation.py").exists()
    assert not (ROOT / "tests" / "test_face_preservation.py").exists()
    for path in ROOT.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "composite_original_head(" not in source
        assert "composite_original_face(" not in source
