"""ASTRA Astronaut Studio — fully generated identity-guided astronaut portraits."""
from __future__ import annotations

import logging
import os
from typing import Final

import spaces
import gradio as gr
import torch
from diffusers import Flux2KleinPipeline
from PIL import Image, UnidentifiedImageError

from image_utils import prepare_image
from studio_logic import STYLE_PROMPTS, run_image_edit
from pulid_diffusers import (
    apply_pulid_to_transformer,
    extract_identity_tokens,
    load_identity_adapter,
)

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

        progress(0.20, desc="Loading trained identity guidance")
        adapter = load_identity_adapter(torch.device("cuda"))

        progress(0.32, desc="Extracting identity features")
        try:
            identity_tokens, identity_reference = extract_identity_tokens(
                prepared, adapter, torch.device("cuda")
            )
        except ValueError as exc:
            raise gr.Error(str(exc)) from exc

        progress(0.42, desc="Generating your complete astronaut portrait")
        with apply_pulid_to_transformer(
            pipe.transformer, adapter, identity_tokens, strength=1.0
        ):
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

        **Trained identity-guided whole-image generation:** ASTRA extracts
        identity features with InsightFace and EVA-CLIP, then injects trained
        PuLID identity tokens into FLUX.2 Klein during denoising. The model
        generates the complete portrait. Original face pixels are never pasted
        into the result. Identity similarity remains experimental and must be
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
