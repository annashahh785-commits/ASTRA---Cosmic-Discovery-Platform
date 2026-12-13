"""ASTRA Astronaut Studio — photorealistic image-to-image prototype.

The model runs in an isolated Hugging Face ZeroGPU Space. ASTRA's main
FastAPI service does not load the image model or hold a Hugging Face token.
"""
from __future__ import annotations

import logging
import os
from typing import Final

import gradio as gr
import spaces
import torch
from diffusers import Flux2KleinPipeline
from PIL import Image, ImageOps, UnidentifiedImageError

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

MODEL_ID: Final = "black-forest-labs/FLUX.2-klein-4B"
MAX_SIDE: Final = 1024
MAX_PIXELS: Final = 20_000_000

# Presets are deliberately fixed: visitors cannot inject prompts or use the
# Space as a general-purpose image-generation endpoint.
STYLE_PROMPTS: Final = {
    "Classic Astronaut": (
        "Create a photorealistic, premium NASA-style astronaut portrait of "
        "the exact person in the reference photograph. Dress the person in a "
        "detailed white extravehicular space suit with realistic fabric, "
        "stitching, mission patches and life-support details. Place them in "
        "a spacecraft observation area with Earth softly visible behind them. "
        "Use a clear, unobstructed, open-face portrait; do not put a visor or "
        "glass over the face."
    ),
    "Mars Explorer": (
        "Create a photorealistic cinematic portrait of the exact person in "
        "the reference photograph as a Mars surface explorer. Dress them in "
        "a realistic advanced exploration suit with subtle mission patches. "
        "Show a scientifically plausible red Martian landscape and habitat "
        "in the background. Frame the person from the chest up, with the "
        "entire face clearly visible and unobstructed; no helmet visor over "
        "the face."
    ),
    "Orbital Mission": (
        "Create a photorealistic documentary-style portrait of the exact "
        "person in the reference photograph aboard an orbital spacecraft. "
        "Dress them in a realistic flight suit with mission details. Show "
        "Earth through a spacecraft window, soft natural window light and "
        "authentic spacecraft details. Keep the person's face fully visible "
        "and unobstructed; no glass or visor over the face."
    ),
}

IDENTITY_INSTRUCTIONS: Final = (
    "IDENTITY PRESERVATION IS THE HIGHEST PRIORITY. Treat the uploaded "
    "photograph as the source image, not merely inspiration. It must remain "
    "the same real person. Preserve their facial identity and geometry: "
    "face shape, jawline, cheeks, forehead, eye shape and spacing, eyebrows, "
    "nose, lips, ears, skin tone, age appearance, hairstyle, hairline and "
    "natural expression. Do not beautify, retouch, idealize, stylize, age, "
    "de-age, change gender presentation, or substitute another face. Keep "
    "the face natural, sharp, correctly proportioned and clearly recognisable. "
    "Change the clothing and background only. Photographic realism, natural "
    "skin texture, realistic anatomy, believable lighting, detailed fabric, "
    "professional space-agency documentary photography."
)

# Model initialization is intentionally at module scope for ZeroGPU.
logger.info("Loading image-editing model: %s", MODEL_ID)
pipe = Flux2KleinPipeline.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.bfloat16,
)
pipe.to("cuda")
logger.info("Astronaut Studio model loaded")


def prepare_image(image: Image.Image) -> Image.Image:
    """Validate, orient, and normalise an image while retaining its proportions."""
    if not isinstance(image, Image.Image):
        raise gr.Error("Upload a JPG, PNG or WebP photograph to continue.")

    if image.width < 64 or image.height < 64:
        raise gr.Error("Please use a larger photograph (at least 64 × 64 pixels).")
    if image.width * image.height > MAX_PIXELS:
        raise gr.Error("This photograph is too large. Please use an image under 20 megapixels.")

    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)

    # Remove source metadata by rebuilding from pixel bytes.
    image = Image.frombytes("RGB", image.size, image.tobytes())

    # Diffusion models work best with dimensions divisible by 16. A centred
    # crop avoids stretching facial proportions to force the target size.
    width = max(256, (image.width // 16) * 16)
    height = max(256, (image.height // 16) * 16)
    if width > image.width or height > image.height:
        scale = max(width / image.width, height / image.height)
        resized = image.resize(
            (round(image.width * scale), round(image.height * scale)),
            Image.Resampling.LANCZOS,
        )
        image = resized
    left = max(0, (image.width - width) // 2)
    top = max(0, (image.height - height) // 2)
    return image.crop((left, top, left + width, top + height))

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
        prepared = prepare_image(image)
        prompt = f"{STYLE_PROMPTS[style]} {IDENTITY_INSTRUCTIONS}"

        progress(0.18, desc="Preparing the astronaut transformation")
        result = pipe(
            image=prepared,
            prompt=prompt,
            num_inference_steps=4,
            guidance_scale=1.0,
        ).images[0]

        progress(0.96, desc="Finishing your portrait")
        result = result.convert("RGB")
        logger.info("Astronaut portrait generated successfully")
        # Show both images together so users can immediately judge likeness.
        return [(prepared, "YOUR ORIGINAL"), (result, "YOUR ASTRONAUT PORTRAIT")]
    except gr.Error:
        raise
    except (UnidentifiedImageError, OSError):
        raise gr.Error("We could not read that image. Try a different JPG or PNG.")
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
                "For privacy, avoid sensitive photographs."
            )

        with gr.Column(scale=2, min_width=340):
            result = gr.Gallery(
                label="03 / Your transformation — compare original and result",
                columns=2,
                rows=1,
                height=430,
                object_fit="contain",
                allow_preview=True,
                show_download_button=True,
                show_share_button=False,
            )
            gr.Markdown(
                "Your original and generated portrait are shown side by side. "
                "Review the face carefully before downloading or sharing."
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
