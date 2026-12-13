"""Static integration contract tests for the PhotoMaker V2 Space entry point."""
import ast
from pathlib import Path

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def test_zero_gpu_is_imported_before_cuda_sensitive_libraries():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    imports = {}
    for index, node in enumerate(tree.body):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.setdefault(alias.name.split(".")[0], index)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.setdefault(node.module.split(".")[0], index)
    assert imports["spaces"] < imports["torch"]
    assert imports["spaces"] < imports["gradio"]


def test_generation_handler_is_zero_gpu_decorated_and_registered():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    transform = next(
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "transform"
    )
    assert any(
        isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Attribute)
        and isinstance(decorator.func.value, ast.Name)
        and decorator.func.value.id == "spaces"
        and decorator.func.attr == "GPU"
        for decorator in transform.decorator_list
    )
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "click"
    ]
    assert any(
        any(keyword.arg == "fn" and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "transform" for keyword in call.keywords)
        for call in calls
    )


def test_generation_uses_trained_photomaker_v2_without_pixel_compositing():
    source = APP_PATH.read_text(encoding="utf-8")
    assert "PhotoMakerStableDiffusionXLAdapterPipeline" in source
    assert 'IDENTITY_MODEL: Final = "TencentARC/PhotoMaker-V2"' in source
    assert 'pm_version="v2"' in source
    assert "input_id_images=[prepared]" in source
    assert "T2IAdapter.from_pretrained" in source
    assert "adapter=adapter" in source
    assert "id_embeds=id_embeds" in source
    assert "composite_original_face" not in source
    assert "composite_original_head" not in source
    assert "face_preservation" not in source
    assert "pulid_diffusers" not in source


def test_space_launch_has_upload_limit_and_does_not_create_public_share_link():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    launch = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "launch"
    )
    kwargs = {keyword.arg: keyword.value for keyword in launch.keywords}
    assert ast.literal_eval(kwargs["max_file_size"]) == "8mb"
    assert ast.literal_eval(kwargs["share"]) is False
