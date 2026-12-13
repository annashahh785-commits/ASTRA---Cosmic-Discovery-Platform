---
title: ASTRA Astronaut Studio
emoji: 🚀
colorFrom: indigo
colorTo: purple
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
python_version: 3.12
pinned: false
---

# ASTRA Astronaut Studio — PhotoMaker V2 identity-guided generation

This Gradio Space is ASTRA's astronaut portrait generator and is configured for Hugging Face ZeroGPU.

## Generator

This implementation uses Tencent ARC's PhotoMaker V2 identity-personalization adapter with an SDXL base model. The uploaded face is encoded into learned identity features and supplied to the diffusion pipeline. The model generates the complete portrait — face, hair, suit, lighting and environment — as one image. ASTRA never pastes, restores, overlays or composites source-face pixels into the output.

## Generation flow

1. Validate and normalize the uploaded photograph.
2. Require exactly one clearly detected face.
3. Extract a 512-dimensional InsightFace identity embedding.
4. Pass the normalized source photo and identity embedding to the trained PhotoMaker V2 adapter.
5. Generate a complete astronaut portrait with an SDXL diffusion model.
6. Return the original and generated images side by side.

## Deployment status

This is a replacement implementation prepared after the previously selected FLUX.2 Klein PuLID checkpoint failed strict state-dictionary loading. PhotoMaker V2 is an independently trained identity-personalization model with an official Diffusers integration and an official Hugging Face Space. This replacement still requires a successful build and hosted inference test in the ASTRA Space before it can be described as working or production-ready.

## References

- PhotoMaker V2 model: https://huggingface.co/TencentARC/PhotoMaker-V2
- PhotoMaker implementation: https://github.com/TencentARC/PhotoMaker
- Official PhotoMaker V2 demo: https://huggingface.co/spaces/TencentARC/PhotoMaker-V2

## Privacy and limitations

- Upload only photographs you own or have permission to process.
- The photograph is processed by the Hugging Face Space.
- One clearly visible face is required.
- Identity similarity is not guaranteed; evaluate results with real photographs before public release.
- The Space uses CPU-based face detection and cloud GPU image generation.
