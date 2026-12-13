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

# ASTRA Astronaut Studio — identity-guided generation prototype

This Gradio Space is the isolated image-inference component for ASTRA. It is designed for Hugging Face ZeroGPU.

## Generator

`black-forest-labs/FLUX.2-klein-4B` generates the complete astronaut portrait. ASTRA supplies the uploaded photograph and a face close-up as visual references. The returned image is the model's generated output: ASTRA does not paste, restore, or composite original face/head pixels into it.

## Current identity-guidance pipeline

1. Validate and normalize the uploaded photograph.
2. MediaPipe Face Landmarker verifies that exactly one face is visible and locates a face region.
3. ASTRA builds a square close-up reference from that face region.
4. FLUX.2 Klein receives two reference images: the full photograph for overall pose/composition and the face close-up for identity guidance.
5. The model generates the complete portrait in one pass. Face, hair, neck, suit, lighting and background are all part of the generated image.
6. The generated image is returned without pixel compositing.

The prompt and two-reference conditioning are guidance, not a biometric identity guarantee. FLUX.2 Klein may still change facial details or produce a lookalike. This implementation intentionally prefers a coherent fully generated portrait over the visibly pasted-face result produced by the previous head-compositing stage.

## Dedicated identity-adapter investigation

A community PuLID implementation now advertises native FLUX.2 Klein weights and uses InsightFace identity embeddings plus EVA-CLIP visual features. Its published implementation is a ComfyUI custom node that patches ComfyUI's FLUX transformer blocks; it is not a drop-in Diffusers adapter. Before adopting it here, ASTRA must validate the transformer architecture, weight dimensions, inference hooks, ZeroGPU memory/runtime requirements, dependency compatibility and licensing in an isolated prototype. Do not assume the ComfyUI node can safely be imported into this Diffusers Space.

References:
- PuLID FLUX.2 implementation: https://github.com/iFayens/ComfyUI-PuLID-Flux2
- Native Klein weights: https://huggingface.co/Fayens/Pulid-Flux2

## Deploy and test

1. Create a Hugging Face Space using the Gradio SDK.
2. Select ZeroGPU hardware in Space settings.
3. Upload the contents of this directory to the Space repository root.
4. Wait for the Space to build and load the model.
5. Test only with photographs you own or have explicit permission to process.
6. From this directory, run `python run_space_smoke.py --space-url https://YOUR-SPACE.hf.space --image ./your-photo.jpg` to verify a real hosted inference request.

## Important limitations

- This is an experimental prototype, not a production service.
- Identity similarity has not been validated against a representative set of real photographs.
- Two visual references and prompt engineering alone cannot guarantee identity preservation.
- The uploaded photograph is processed by the Hugging Face Space. Do not upload sensitive photographs.
- The Space uses `mediapipe==0.10.21` and Python 3.12.
- ZeroGPU is quota-limited and may queue requests or be temporarily unavailable.
- Fixed astronaut styles are provided instead of unrestricted prompts.

## Connect it to the ASTRA website

After the Space is running, copy its public `*.hf.space` host into
`frontend-claude/ASTRA_NASA_frontend/config.js`:

```js
window.ASTRA_CONFIG = Object.freeze({
  apiBase: "https://YOUR-ASTRA-API.onrender.com",
  astronautStudioUrl: "https://YOUR-SPACE-HOST.hf.space"
});
```

Set `apiBase` to the deployed FastAPI origin as well. Add that frontend origin to the backend's `ASTRA_FRONTEND_ORIGINS` environment variable for CORS. This configuration is public frontend data only; never place an HF access token in it.
