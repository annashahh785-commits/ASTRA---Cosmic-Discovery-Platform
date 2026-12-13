"""ASTRA Astronaut Studio — image-to-image astronaut portrait prototype."""
from __future__ import annotations

import logging
import os
from typing import Final

import gradio as gr
import spaces
import torch
from diffusers import Flux2KleinPipeline
from PIL import Image, UnidentifiedImageError

from image_utils import prepare_image

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

MODEL_ID: Final = "black-forest-labs/FLUX.2-klein-4B"

STYLE_PROMPTS: Final = {
    "Classic Astronaut": (
        "Create a photorealistic NASA-style portrait of the exact person in "
        "the reference photograph. Dress them in a detailed white astronaut "
        "suit with realistic fabric, stitching and mission patches. Show a "
        "spacecraft observation area with Earth behind them. Keep the face "
        "open, clear and unobstructed; no visor over the face."
    ),
    "Mars Explorer": (
        "Create a photorealistic portrait of the exact person in the "
        "reference photograph as a Mars surface explorer. Add a realistic "
        "advanced exploration suit and a scientifically plausible Martian "
        "landscape. Frame chest-up; keep the entire face visible and "
        "unobstructed, with no helmet visor over the face."
    ),
    "Orbital Mission": (
        "Create a photorealistic documentary portrait of the exact person "
        "in the reference photograph aboard an orbital spacecraft. Dress "
        "them in a realistic flight suit. Show Earth through a spacecraft "
        "window and natural window light. Keep the face fully visible and "
        "unobstructed; no glass or visor over the face."
    ),
}

IDENTITY_INSTRUCTIONS: Final = (
    "IDENTITY PRESERVATION IS THE HIGHEST PRIORITY. Use the uploaded "
    "photograph as the source image, not merely inspiration. Preserve the "
    "same person's facial identity and geometry: face shape, jawline, "
    "cheeks, forehead, eyes and spacing, eyebrows, nose, lips, ears, skin "
    "tone, age appearance, hairstyle, hairline and natural expression. "
    "Do not beautify, retouch, idealize, stylize, age or de-age the person, "
    "or substitute another face. Change clothing and background only. "
    "Keep natural skin texture, realistic anatomy, believable lighting, "
    "detailed suit fabric and professional space-agency documentary realism."
)

# Hugging Face ZeroGPU requires the model to be declared at module scope.
logger.info("Loading image-editing model: %s", MODEL_ID)
pipe = Flux2KleinPipeline.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.bfloat16,
)
pipe.to("cuda")
logger.info("Astronaut Studio model loaded")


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

        prompt = f"{STYLE_PROMPTS[style]} {IDENTITY_INSTRUCTIONS}"
        progress(0.18, desc="Creating your astronaut portrait")

        generated = pipe(
            image=prepared,
            prompt=prompt,
            num_inference_steps=4,
            guidance_scale=1.0,
        ).images[0]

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

        **Identity-first editing is experimental.** AI image editing can still
        alter facial details; exact identity preservation cannot be guaranteed.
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
                "Use a clear, front-facing photo with your face unobstructed. "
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
demo.launch(max_file_size="8mb", show_error=False)
