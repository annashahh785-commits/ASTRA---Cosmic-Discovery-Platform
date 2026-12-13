"""Small, testable application logic for ASTRA Astronaut Studio."""
from typing import Any

STYLE_PROMPTS = {
    "Classic Astronaut": (
        "Generate a completely new, photorealistic chest-up astronaut portrait "
        "of the person shown in the reference photographs. The person wears a "
        "detailed white space-agency flight suit with realistic fabric, "
        "stitching and restrained mission patches. Place them in a spacecraft "
        "observation area with Earth visible behind them. Keep the face open "
        "and unobstructed, with no visor covering it. Compose the face, neck, "
        "suit and environment as one naturally photographed scene."
    ),
    "Mars Explorer": (
        "Generate a completely new, photorealistic chest-up portrait of the "
        "person shown in the reference photographs as a Mars surface explorer. "
        "They wear a realistic advanced exploration suit, standing in a "
        "scientifically plausible Martian landscape. Keep the entire face "
        "visible and unobstructed, with no helmet visor covering it. Compose "
        "the face, neck, suit and environment as one naturally photographed scene."
    ),
    "Orbital Mission": (
        "Generate a completely new, photorealistic documentary portrait of "
        "the person shown in the reference photographs aboard an orbital "
        "spacecraft. They wear a realistic flight suit. Show Earth through a "
        "spacecraft window with natural window light. Keep the face fully "
        "visible and unobstructed, with no glass or visor covering it. Compose "
        "the face, neck, suit and environment as one naturally photographed scene."
    ),
}

IDENTITY_INSTRUCTIONS = (
    "IDENTITY IS THE HIGHEST VISUAL PRIORITY. The reference photographs show "
    "one and the same real person. Generate that person, not a lookalike or "
    "an invented character. Preserve recognizable identity cues: overall "
    "face shape, jawline, cheeks, forehead, eye shape and spacing, eyebrows, "
    "nose, lips, ears, skin tone, apparent age, hairline, hairstyle and "
    "natural expression. Do not change the person's gender presentation, "
    "beautify, idealize, stylize, age or de-age them. The close-up reference "
    "is provided specifically for facial identity; the full photograph "
    "provides pose, clothing context and composition. Render the whole image "
    "in one coherent generative pass: face, hair, neck, clothing, lighting "
    "and background must belong to the same scene. Do not paste, cut out, "
    "overlay or reproduce a rectangular/oval photo fragment. Use natural "
    "skin texture, anatomically plausible features, consistent light, "
    "realistic suit materials and professional space-agency photography."
)


def build_prompt(style: str, *, has_identity_reference: bool = True) -> str:
    """Return an identity-first prompt for one of the fixed astronaut styles."""
    if style not in STYLE_PROMPTS:
        raise ValueError("Choose one of the available astronaut missions.")
    prompt = STYLE_PROMPTS[style] + " " + IDENTITY_INSTRUCTIONS
    if has_identity_reference:
        prompt += (
            " Reference order: first image is the full source photograph; "
            "second image is a close-up of the same person's face. Treat both "
            "as references to the same individual. Give the face close-up "
            "priority for identity, while using the full image for pose and "
            "overall framing. Do not interpret the references as two people."
        )
    return prompt


def run_image_edit(
    pipe: Any,
    image: Any,
    style: str,
    identity_reference: Any | None = None,
) -> Any:
    """Generate the complete portrait from the source and optional face reference."""
    prompt = build_prompt(style, has_identity_reference=identity_reference is not None)
    reference_images = [image, identity_reference] if identity_reference is not None else image
    result = pipe(
        image=reference_images,
        prompt=prompt,
        num_inference_steps=4,
        guidance_scale=1.0,
    )
    images = getattr(result, "images", None)
    if not images:
        raise RuntimeError("The image model returned no generated image.")
    return images[0]
