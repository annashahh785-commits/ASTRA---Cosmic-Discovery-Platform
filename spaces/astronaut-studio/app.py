"""ASTRA Astronaut Studio — experimental FLUX.2 Klein image editor.

This Space is intentionally isolated from the ASTRA FastAPI application.
It accepts one image and a fixed style preset; it does not expose arbitrary
prompts or store a user gallery.
"""
from __future__ import annotations

import logging
import os
from typing import Final

import gradio as gr
import spaces
import torch
from diffusers import Flux2KleinPipeline
from PIL import Image, ImageOps

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

MODEL_ID: Final = "black-forest-labs/FLUX.2-klein-4B"
MAX_INPUT_BYTES: Final = 8 * 1024 * 1024
MAX_SIDE: Final = 1024
ALLOWED_MODES: Final = {"RGB", "RGBA"}

STYLE_PROMPTS: Final = {
    "Classic Astronaut": (
        "Transform the provided photograph into a cinematic, photorealistic "
        "astronaut portrait in a modern white space suit, with a detailed but "
        "unobtrusive helmet and a softly visible orbital station background."
    ),
    "Mars Explorer": (
        "Transform the provided photograph into a photorealistic astronaut "
        "portrait wearing a realistic exploration suit on the surface of Mars, "
        "with a distant red landscape and subtle spacecraft details."
    ),
    "Orbital Mission": (
        "Transform the provided photograph into a photorealistic portrait of "
        "an astronaut inside an orbital spacecraft, with Earth softly visible "
        "through a window and realistic mission lighting."
    ),
}

IDENTITY_INSTRUCTIONS: Final = (
    "CRITICAL EDITING INSTRUCTIONS: Use the input photograph as the identity "
    "reference. Preserve the same person's recognisable face, facial geometry, "
    "eye shape, nose, mouth, jawline, skin tone, age appearance, and expression "
    "as closely as possible. Do not beautify, idealize, age, de-age, or replace "
    "the person. Keep the face unobstructed, naturally lit, and clearly visible. "
    "Change clothing, environment, and scene only. The result must remain a "
    "photorealistic edit of the same person."
)

# ZeroGPU provides a CUDA-compatible emulation context during Space startup.
# Keep model initialization at module scope as required by ZeroGPU.
logger.info("Loading %s", MODEL_ID)
pipe = Flux2KleinPipeline.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.bfloat16,
)
pipe.to("cuda")
logger.info("Model loaded")


def _prepare_image(image: Image.Image) -> Image.Image:
    if not isinstance(image, Image.Image):
        raise gr.Error("Please upload a valid image.")

    if image.mode not in ALLOWED_MODES:
        image = image.convert("RGB")
    else:
        image = image.convert("RGB")

    image = ImageOps.exif_transpose(image)
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)

    # Keep dimensions divisible by 16 for robust diffusion preprocessing.
    width = max(256, (image.width // 16) * 16)
    height = max(256, (image.height // 16) * 16)
    if (width, height) != image.size:
        image = image.resize((width, height), Image.Resampling.LANCZOS)

    return image


@spaces.GPU(duration=120)
def transform(image: Image.Image, style: str, consent: bool) -> Image.Image:
    if not consent:
        raise gr.Error("Please confirm that you have permission to use this photograph.")

    if style not in STYLE_PROMPTS:
        raise gr.Error("Choose one of the available astronaut styles.")

    try:
        prepared = _prepare_image(image)
        prompt = f"{STYLE_PROMPTS[style]} {IDENTITY_INSTRUCTIONS}"
        result = pipe(
            image=prepared,
            prompt=prompt,
            num_inference_steps=4,
            guidance_scale=1.0,
        ).images[0]
        return result.convert("RGB")
    except gr.Error:
        raise
    except Exception as exc:  # Do not expose provider internals to visitors.
        logger.exception("Astronaut image transformation failed")
        raise gr.Error(
            "Image generation failed. The free GPU may be busy or unavailable. "
            "Please try again later."
        ) from exc


with gr.Blocks(
    title="ASTRA Astronaut Studio",
    theme=gr.themes.Base(
        primary_hue="indigo",
        secondary_hue="violet",
        neutral_hue="slate",
    ),
) as demo:
    gr.Markdown(
        """
        # 🚀 ASTRA Astronaut Studio
        Transform a photograph into an astronaut portrait.

        **Experimental identity-preserving edit:** generated results may still
        change facial details. Exact identity preservation is not guaranteed.
        """
    )
    with gr.Row():
        with gr.Column():
            source = gr.Image(
                label="Your photograph",
                type="pil",
                image_mode="RGB",
                sources=["upload"],
            )
            style = gr.Radio(
                choices=list(STYLE_PROMPTS),
                value="Classic Astronaut",
                label="Mission style",
            )
            consent = gr.Checkbox(
                label=(
                    "I own this photograph or have permission to edit it, "
                    "and I agree to send it to this Hugging Face Space for processing."
                ),
                value=False,
            )
            generate = gr.Button("Generate astronaut portrait", variant="primary")
        with gr.Column():
            output = gr.Image(label="Generated portrait", type="pil")
            note = gr.Markdown(
                "Your image is processed by this hosted demo. Do not upload "
                "sensitive photographs. No public gallery is provided."
            )

    generate.click(
        fn=transform,
        inputs=[source, style, consent],
        outputs=[output],
        api_name="transform",
    )

demo.queue(default_concurrency_limit=1, max_size=8)
demo.launch()
