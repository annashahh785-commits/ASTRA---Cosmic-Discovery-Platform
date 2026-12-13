"""ASTRA Astronaut Studio — image-to-image astronaut portrait prototype."""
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
    composite_original_head,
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
    logger.exception("Face-preservation model could not be prepared")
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
                "ASTRA's face-preservation component is unavailable. "
                "Generation is paused rather than returning a portrait that "
                "may change your face. Please try again later."
            )

        progress(0.16, desc="Mapping your original facial structure")
        try:
            face_landmarks = detect_single_face_landmarks(
                prepared, FACE_LANDMARKER_PATH
            )
        except ValueError as exc:
            raise gr.Error(str(exc)) from exc

        progress(0.24, desc="Preparing a dedicated identity reference")
        identity_reference = build_identity_reference(prepared, face_landmarks)

        progress(0.32, desc="Creating your astronaut portrait")
        generated = run_image_edit(
            pipe, prepared, style, identity_reference=identity_reference
        )

        progress(0.72, desc="Mapping the generated head position")
        try:
            generated_landmarks = detect_single_face_landmarks(
                generated, FACE_LANDMARKER_PATH
            )
            progress(0.88, desc="Aligning and restoring your original head")
            generated = composite_original_head(
                prepared, generated, face_landmarks, generated_landmarks
            )
        except ValueError as exc:
            raise gr.Error(
                "ASTRA could not safely align the generated head with your "
                "original photo. Your result was not returned. Please try "
                "again with a clear, front-facing photograph."
            ) from exc

        progress(0.96, desc="Finishing your portrait")
        generated = generated.convert("RGB")
        logger.info("Astronaut portrait generated successfully")
        return [(prepared, "YOUR ORIGINAL"), (generated, "YOUR ASTRONAUT PORTRAIT")]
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

        Turn your own photograph into a realistic astronaut portrait.
        Choose a mission, upload a clear photo, and generate your portrait.

        **Identity-guided, head-preserving editing:** ASTRA gives FLUX both
        your full photograph and a dedicated face close-up as references. It
        then aligns the original head to the generated portrait and restores
        the face, hairline and most of the hair region. Review every result
        before sharing; no generative system can guarantee a perfect match.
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
                "For best alignment, use a sharp, front-facing portrait with "
                "one person, visible hairline and unobstructed facial features. "
                "Avoid uploading sensitive photographs."
            )

        with gr.Column(scale=2, min_width=340):
            result = gr.Gallery(
                label="03 / Compare your original and astronaut portrait",
                columns=2,
                rows=1,
                height=430,
                object_fit="contain",
                allow_preview=True,
                show_download_button=True,
                show_share_button=False,
            )
            gr.Markdown(
                "Review the face carefully before downloading or sharing your portrait."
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
