"""Static contract tests for the trained PhotoMaker V2 identity path."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"


def test_photomaker_v2_model_and_trained_adapter_are_selected():
    source = APP.read_text(encoding="utf-8")
    assert 'BASE_MODEL: Final = "SG161222/RealVisXL_V4.0"' in source
    assert 'IDENTITY_MODEL: Final = "TencentARC/PhotoMaker-V2"' in source
    assert 'weight_name="photomaker-v2.bin"' in source
    assert 'pm_version="v2"' in source


def test_identity_embedding_is_passed_into_generation():
    source = APP.read_text(encoding="utf-8")
    assert "FaceAnalysis2(" in source
    assert "analyze_faces(face_analyzer, bgr)" in source
    assert 'faces[0]["embedding"]' in source
    assert "id_embeds=id_embeds" in source
    assert "input_id_images=[prepared]" in source


def test_no_old_broken_klein_pulid_adapter_is_used():
    source = APP.read_text(encoding="utf-8")
    assert "Flux2KleinPipeline" not in source
    assert "load_identity_adapter" not in source
    assert "pulid_diffusers" not in source
    assert "composite_original_face" not in source
    assert "composite_original_head" not in source
