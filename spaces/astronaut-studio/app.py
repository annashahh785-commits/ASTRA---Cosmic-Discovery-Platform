"""ASTRA Astronaut Studio — PhotoMaker V2 identity-guided generation."""
from __future__ import annotations

import logging
import os
from typing import Final

import numpy as np
import spaces
import gradio as gr
import torch
from diffusers import EulerDiscreteScheduler, T2IAdapter
from PIL import Image, UnidentifiedImageError
from photomaker import (
    FaceAnalysis2,
    PhotoMakerStableDiffusionXLAdapterPipeline,
    analyze_faces,
)

from image_utils import prepare_image

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("astra.astronaut_studio")

BASE_MODEL: Final = "SG161222/RealVisXL_V4.0"
IDENTITY_MODEL: Final = "TencentARC/PhotoMaker-V2"
TRIGGER_WORD: Final = "img"

STYLE_PROMPTS: Final = {
    "Classic Astronaut": (
        "A cinematic, photorealistic chest-up portrait of a person img wearing "
        "a detailed white astronaut flight suit, realistic stitching and subtle "
        "mission patches, inside a spacecraft observation module, Earth visible "
        "through a large window, face fully visible, natural skin texture, "
        "professional space-agency portrait photography."
    ),
    "Mars Explorer": (
        "A cinematic, photorealistic chest-up portrait of a person img as a "
        "Mars surface explorer, wearing a realistic advanced exploration suit, "
        "standing on the Martian surface with a rover and distant habitat, "
        "dramatic but natural sunlight, face fully visible and unobstructed, "
        "professional documentary photography."
    ),
    "Orbital Mission": (
        "A photorealistic portrait of a person img aboard an orbital spacecraft, "
        "wearing a realistic flight suit, floating near a spacecraft window with "
        "Earth below, soft natural window light, face fully visible, detailed "
        "fabric and believable space-station environment."
    ),
}

NEGATIVE_PROMPT: Final = (
    "face cutout, pasted face, collage, overlay, mask, duplicate person, "
    "different person, distorted face, asymmetrical eyes, bad anatomy, "
    "extra fingers, missing fingers, blurry, low quality, watermark, text"
)

# ZeroGPU model loading is intentionally declared at module scope.
logger.info("Loading PhotoMaker base model: %s", BASE_MODEL)
adapter = T2IAdapter.from_pretrained(
    "TencentARC/t2i-adapter-sketch-sdxl-1.0",
    torch_dtype=torch.float16,
    variant="fp16",
).to("cuda")

pipe = PhotoMakerStableDiffusionXLAdapterPipeline.from_pretrained(
    BASE_MODEL,
    adapter=adapter,
    torch_dtype=torch.float16,
    use_safetensors=True,
    variant="fp16",
).to("cuda")

logger.info("Loading trained PhotoMaker V2 identity adapter: %s", IDENTITY_MODEL)
pipe.load_photomaker_adapter(
    IDENTITY_MODEL,
    subfolder="",
    weight_name="photomaker-v2.bin",
    trigger_word=TRIGGER_WORD,
    pm_version="v2",
)
pipe.id_encoder.to("cuda")
pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config)
pipe.fuse_lora()
pipe.to("cuda")

# Face detection/recognition runs on CPU; image generation runs on ZeroGPU.
face_analyzer = FaceAnalysis2(
    providers=["CPUExecutionProvider"],
    allowed_modules=["detection", "recognition"],
)
face_analyzer.prepare(ctx_id=-1, det_size=(640, 640))
logger.info("ASTRA PhotoMaker V2 pipeline and face analyzer loaded")


@spaces.GPU()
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
    if image is None:
        raise gr.Error("Upload a clear photograph before generating.")

    stage = "starting generation"
    try:
        stage = "preparing photograph"
        progress(0.08, desc="Preparing your photograph")
        prepared = prepare_image(image)

        stage = "checking reference face"
        progress(0.18, desc="Checking the reference face")
        # InsightFace expects BGR pixels. Only the embedding is passed to the
        # generator; no source pixels are copied into the generated portrait.
        bgr = np.asarray(prepared)[:, :, ::-1].copy()
        faces = analyze_faces(face_analyzer, bgr)
        if len(faces) != 1:
            raise gr.Error(
                "Please upload a photograph showing exactly one clearly visible face."
            )
        # InsightFace returns float32 embeddings, while the ZeroGPU PhotoMaker\n        # identity encoder is loaded in fp16. Match both device and dtype before\n        # the embedding enters its linear layers (otherwise mat1/mat2 mismatch).\n        id_encoder_dtype = next(pipe.id_encoder.parameters()).dtype\n        id_embeds = torch.from_numpy(\n            np.asarray(faces[0]["embedding"], dtype=np.float32)\n        ).unsqueeze(0).to(device="cuda", dtype=id_encoder_dtype)\n
        prompt = STYLE_PROMPTS[style]
        generator = torch.Generator(device="cuda").manual_seed(
            int.from_bytes(os.urandom(4), "big")
        )

        stage = "preparing identity features"
        progress(0.32, desc="Loading trained identity features")
        logger.info("Starting PhotoMaker V2 astronaut generation: style=%s", style)

        stage = "running PhotoMaker V2 diffusion pipeline"
        progress(0.42, desc="Generating a complete astronaut portrait")
        result = pipe(
            prompt=prompt,
            # The adapter pipeline cannot infer dimensions when image=None.
            # Set explicit SDXL output dimensions for text-to-image generation.
            height=1024,
            width=1024,
            input_id_images=[prepared],
            id_embeds=id_embeds,
            negative_prompt=NEGATIVE_PROMPT,
            num_images_per_prompt=1,
            num_inference_steps=30,
            start_merge_step=12,
            guidance_scale=5.0,
            generator=generator,
            image=None,
            adapter_conditioning_scale=0.0,
            adapter_conditioning_factor=0.0,
        )
        stage = "validating generated image"
        if not result.images:
            raise RuntimeError("PhotoMaker returned no generated image.")

        generated = result.images[0].convert("RGB")
        logger.info("PhotoMaker V2 returned a newly generated astronaut portrait")
        progress(0.96, desc="Finishing your portrait")
        return [
            (prepared, "YOUR ORIGINAL"),
            (generated, "YOUR GENERATED ASTRONAUT PORTRAIT"),
        ]

    except gr.Error:
        raise
    except (ValueError, UnidentifiedImageError, OSError) as exc:
        logger.exception("Astronaut photograph validation/decoding failed")
        raise gr.Error(f"Photograph processing failed: {exc}") from exc
    except Exception as exc:
        logger.exception("PhotoMaker V2 generation failed")
        # Keep the real exception in the Space logs; never mislabel a model
        # or checkpoint error as a busy GPU.
        # Include the exception message and stage so a failed hosted inference
        # can be diagnosed from the UI without asking the user to open logs.
        detail = str(exc).strip() or "No additional exception message was provided."
        raise gr.Error(
            f"Astronaut generation failed during {stage} "
            f"({type(exc).__name__}): {detail}"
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

        Turn your photograph into a newly generated astronaut portrait.

        **Identity-guided generation:** ASTRA uses Tencent ARC's trained
        PhotoMaker V2 identity adapter with a face embedding and an SDXL
        diffusion model. The entire portrait — face, suit, lighting and
        environment — is generated by the model. Original face pixels are
        never pasted, restored or composited into the result.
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
                    "I own this photograph or have permission to use it, "
                    "and I consent to its processing by this Hugging Face Space."
                ),
                value=False,
            )
            generate = gr.Button(
                "GENERATE MY ASTRONAUT PORTRAIT", variant="primary"
            )
            gr.Markdown(
                "Use a sharp, front-facing photograph with exactly one person "
                "and an unobstructed face. Avoid sensitive photographs."
            )

        with gr.Column(scale=2, min_width=340):
            result = gr.Gallery(
                label="03 / Original and generated portrait",
                columns=2,
                rows=1,
                height=430,
                object_fit="contain",
                allow_preview=True,
                show_download_button=True,
                show_share_button=False,
            )
            gr.Markdown(
                "PhotoMaker V2 generates a new image from learned identity "
                "features. Review the resemblance before downloading."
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
