"""ASTRA Astronaut Studio — fully generated identity-guided astronaut portraits."""
from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Final
from urllib.request import urlopen

import spaces
import gradio as gr
import torch
from diffusers import Flux2KleinPipeline
from PIL import Image, UnidentifiedImageError

from face_preservation import (
    FACE_MODEL_SHA256,
    FACE_MODEL_URL,
    build_identity_reference,
    detect_single_face_landmarks,
)
from image_utils import prepare_image
from studio_logic import STYLE_PROMPTS, run_image_edit

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

MODEL_ID: Final = "black-forest-labs/FLUX.2-klein-4B"


# Hugging Face ZeroGPU requires the model to be declared at module scope.
logger.info("Loading image-editing model: %s", MODEL_ID)
pipe = Flux2KleinPipeline.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.bfloat16,
)
pipe.to("cuda")
logger.info("Astronaut Studio model loaded")


def ensure_face_landmarker_model() -> str:
    """Download and verify the small face-landmark model once at startup."""
    model_path = Path("/tmp/astra_face_landmarker.task")
    if model_path.exists():
        digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
        if digest == FACE_MODEL_SHA256:
            return str(model_path)
        model_path.unlink()

    temporary_path = model_path.with_suffix(".download")
    logger.info("Downloading face-landmarker model")
    with urlopen(FACE_MODEL_URL, timeout=45) as response:
        model_bytes = response.read()
    digest = hashlib.sha256(model_bytes).hexdigest()
    if digest != FACE_MODEL_SHA256:
        raise RuntimeError("Face-landmarker model checksum verification failed.")
    temporary_path.write_bytes(model_bytes)
    temporary_path.replace(model_path)
    logger.info("Face-landmarker model verified")
    return str(model_path)


try:
    FACE_LANDMARKER_PATH: str | None = ensure_face_landmarker_model()
except Exception:
    logger.exception("Face reference preparation model could not be prepared")
    FACE_LANDMARKER_PATH = None


@spaces.GPU(duration=120)
def transform(
    image: Image.Image,
    style: str,
    consent: bool,
    progress: gr.Progress = gr.Progress(track_tqdm=True),
):
    if not consent:
        raise gr.Error("Please confirm that you have permission to use this photograph.")
    if style not in STYLE_PROMPTS:
        raise gr.Error("Choose one of the available astronaut missions.")

    try:
        progress(0.08, desc="Preparing your photograph")
        try:
            prepared = prepare_image(image)
        except ValueError as exc:
            raise gr.Error(str(exc)) from exc

        if FACE_LANDMARKER_PATH is None:
            raise gr.Error(
                "ASTRA's face-reference preparation component is unavailable. "
                "Generation is paused. Please try again later."
            )

        progress(0.20, desc="Preparing your identity reference")
        try:
            face_landmarks = detect_single_face_landmarks(
                prepared, FACE_LANDMARKER_PATH
            )
        except ValueError as exc:
            raise gr.Error(str(exc)) from exc

        identity_reference = build_identity_reference(prepared, face_landmarks)

        progress(0.32, desc="Generating your complete astronaut portrait")
        generated = run_image_edit(
            pipe, prepared, style, identity_reference=identity_reference
        )

        # The result must be a single model-generated image. Never paste,
        # restore, or composite pixels from the uploaded photograph.
        progress(0.94, desc="Finishing your generated portrait")
        generated = generated.convert("RGB")
        logger.info("Fully generated astronaut portrait returned without compositing")
        return [(prepared, "YOUR ORIGINAL"), (generated, "YOUR GENERATED ASTRONAUT PORTRAIT")]
    except gr.Error:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        logger.warning("Uploaded image could not be processed: %s", type(exc).__name__)
        raise gr.Error("We could not read that photograph. Try another JPG or PNG.") from exc
    except Exception as exc:
        logger.exception("Astronaut portrait generation failed")
        raise gr.Error(
            "Generation could not be completed. The free GPU may be busy or "
            "temporarily unavailable. Please try again later."
        ) from exc


with gr.Blocks(
    title="ASTRA Astronaut Studio",
    theme=gr.themes.Base(
        primary_hue="indigo",
        secondary_hue="violet",
        neutral_hue="slate",
    ),
    delete_cache=(3600, 3600),
    analytics_enabled=False,
) as demo:
    gr.Markdown(
        """
        # ASTRA / ASTRONAUT STUDIO
        ### See yourself among the stars.

        Turn your own photograph into a newly generated astronaut portrait.
        Choose a mission, upload a clear photo, and generate your portrait.

        **Whole-image generation with identity references:** ASTRA gives
        FLUX.2 Klein your full photograph and a dedicated face close-up as
        visual references. The model generates the complete portrait as one
        coherent image. ASTRA does not paste the original face or head onto
        the result. Identity similarity is still experimental and must be
        evaluated with real photographs.
        """
    )

    with gr.Row(equal_height=False):
        with gr.Column(scale=1, min_width=280):
            source = gr.Image(
                label="01 / Upload your photograph",
                type="pil",
                image_mode="RGB",
                sources=["upload"],
                height=340,
            )
            style = gr.Radio(
                choices=list(STYLE_PROMPTS),
                value="Classic Astronaut",
                label="02 / Choose your mission",
            )
            consent = gr.Checkbox(
                label=(
                    "I own this photograph or have permission to edit it, "
                    "and I consent to its processing by this Hugging Face Space."
                ),
                value=False,
            )
            generate = gr.Button("GENERATE MY ASTRONAUT PORTRAIT", variant="primary")
            gr.Markdown(
                "For best results, use a sharp, front-facing portrait with "
                "one person and unobstructed facial features. Avoid uploading "
                "sensitive photographs."
            )

        with gr.Column(scale=2, min_width=340):
            result = gr.Gallery(
                label="03 / Compare your original and generated portrait",
                columns=2,
                rows=1,
                height=430,
                object_fit="contain",
                allow_preview=True,
                show_download_button=True,
                show_share_button=False,
            )
            gr.Markdown(
                "The complete image is generated by the model. Review identity "
                "similarity carefully before downloading or sharing."
            )

    generate.click(
        fn=transform,
        inputs=[source, style, consent],
        outputs=[result],
        api_name="transform",
        show_progress="full",
    )

demo.queue(default_concurrency_limit=1, max_size=8)
demo.launch(max_file_size="8mb", show_error=False, share=False)
