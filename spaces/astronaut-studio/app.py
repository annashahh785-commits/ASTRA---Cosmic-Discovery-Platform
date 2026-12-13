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
from PIL import Image, UnidentifiedImageError
from image_utils import prepare_image

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

MODEL_ID: Final = "black-forest-labs/FLUX.2-klein-4B"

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


""ASTRA Astronaut Studio — photorealistic image-to-image prototype.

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
from PIL import Image, UnidentifiedImageError
from image_utils import prepare_image

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

MODEL_ID: Final = "black-forest-labs/FLUX.2-klein-4B"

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

    # Diffusion models work best with dimensions divisible by 16. Keep the
    # original aspect ratio; only trim at most 15 edge pixels per dimension.
    width = max(64, (image.width // 16) * 16)
    height = max(64, (image.height // 16) * 16)
    left = max(0, (image.width - width) // 2)
    top = max(0, (image.height - height) // 2)
    return image.crop((left, top, left + width, top + height))
