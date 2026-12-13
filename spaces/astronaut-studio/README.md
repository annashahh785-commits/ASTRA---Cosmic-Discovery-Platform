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

`black-forest-labs/FLUX.2-klein-4B` generates the complete astronaut portrait. ASTRA extracts an InsightFace identity embedding and EVA-CLIP visual embedding, converts them into trained PuLID identity tokens, and injects learned identity corrections into the Diffusers FLUX.2 Klein transformer blocks during denoising. The original photo and detected face crop are also supplied as visual references. The returned image is model-generated: ASTRA never pastes, restores, or composites original face/head pixels.

## Current identity-guidance pipeline

1. Validate and normalize the uploaded photograph.
2. InsightFace requires exactly one detected face and extracts a 512-dimensional identity embedding. Ambiguous multi-person photos are rejected.
3. EVA-CLIP extracts a 768-dimensional visual feature from the detected face crop.
4. The trained Klein-specific PuLID IDFormer converts the two embeddings into four identity tokens.
5. ASTRA injects trained PuLID cross-attention corrections into the Diffusers FLUX.2 Klein double-stream and single-stream transformer blocks during generation.
6. FLUX.2 Klein generates the complete astronaut portrait. A temporary patch context restores every original transformer forward method in a finally block after inference.

The adapter loader uses strict state-dictionary validation. If checkpoint keys or hidden dimensions do not match the running transformer, generation fails rather than silently creating random projections. The output is never composited with source pixels.

## Identity and deployment status

This is an experimental Diffusers port of the published PuLID-Flux2 Klein architecture. The upstream reference implementation is a ComfyUI extension, so this port must pass hosted inference validation before it can be called production-ready. Automated tests can verify the injection contract and restoration behavior, but only real GPU runs can establish whether the trained checkpoint, current Diffusers version, and ZeroGPU runtime are compatible and whether identity similarity is acceptable.

The additional runtime dependencies are InsightFace with CPU ONNX Runtime, EVA-CLIP, and the 1.36 GB native Klein PuLID checkpoint. First use may take longer while the face models and checkpoint are downloaded and cached. ZeroGPU has daily quotas and may queue requests.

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
- The Space uses InsightFace with CPU ONNX Runtime, EVA-CLIP, and Python 3.12.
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
