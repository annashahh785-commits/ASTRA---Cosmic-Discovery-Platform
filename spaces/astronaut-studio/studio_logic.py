"""Small, testable application logic for ASTRA Astronaut Studio."""
from typing import Any

STYLE_PROMPTS = {
    "Classic Astronaut": (
        "Create a photorealistic NASA-style portrait of the exact person in "
        "the reference photograph. Dress them in a detailed white astronaut "
        "suit with realistic fabric, stitching and mission patches. Show a "
        "spacecraft observation area with Earth behind them. Keep the face "
        "open, clear and unobstructed; no visor over the face. Keep the head "
        "position, head size, camera angle and crop aligned with the "
        "reference; do not rotate, zoom or reposition the person's head."
    ),
    "Mars Explorer": (
        "Create a photorealistic portrait of the exact person in the "
        "reference photograph as a Mars surface explorer. Add a realistic "
        "advanced exploration suit and a scientifically plausible Martian "
        "landscape. Frame chest-up; keep the entire face visible and "
        "unobstructed, with no helmet visor over the face. Keep the head "
        "position, head size, camera angle and crop aligned with the "
        "reference; do not rotate, zoom or reposition the person's head."
    ),
    "Orbital Mission": (
        "Create a photorealistic documentary portrait of the exact person "
        "in the reference photograph aboard an orbital spacecraft. Dress "
        "them in a realistic flight suit. Show Earth through a spacecraft "
        "window and natural window light. Keep the face fully visible and "
        "unobstructed; no glass or visor over the face. Keep the head "
        "position, head size, camera angle and crop aligned with the "
        "reference; do not rotate, zoom or reposition the person's head."
    ),
}

IDENTITY_INSTRUCTIONS = (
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


def build_prompt(style: str) -> str:
    """Return a fixed, identity-first prompt for an allowed style."""
    if style not in STYLE_PROMPTS:
        raise ValueError("Choose one of the available astronaut missions.")
    return STYLE_PROMPTS[style] + " " + IDENTITY_INSTRUCTIONS


def run_image_edit(pipe: Any, image: Any, style: str) -> Any:
    """Run the fixed image-to-image inference call against an injected pipeline."""
    prompt = build_prompt(style)
    result = pipe(
        image=image,
        prompt=prompt,
        num_inference_steps=4,
        guidance_scale=1.0,
    )
    images = getattr(result, "images", None)
    if not images:
        raise RuntimeError("The image model returned no generated image.")
    return images[0]
