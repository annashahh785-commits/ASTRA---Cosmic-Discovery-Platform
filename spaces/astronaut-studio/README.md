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

# ASTRA Astronaut Studio — inference prototype

This Gradio Space is the isolated image-inference component for ASTRA. It is designed for Hugging Face ZeroGPU.

## Model

`black-forest-labs/FLUX.2-klein-4B` (Apache-2.0). The generator creates the astronaut scene; it is not trusted to preserve facial identity by prompting alone.

## Face-preservation pipeline

1. MediaPipe Face Landmarker detects a single face in the uploaded image.
2. The image model generates the astronaut scene.
3. ASTRA creates a softly feathered mask around the detected facial oval and composites that region from the original upload over the generated image.
4. If face detection fails, multiple people are detected, or the face-landmarker asset is unavailable, generation is stopped rather than silently returning an unprotected result.

The Face Landmarker asset is downloaded from Google's MediaPipe model storage at startup and checked against a pinned SHA-256 digest. The original central face region is therefore restored from the uploaded image, rather than relying only on a text prompt. Hair, ears, neck, lighting and the blend boundary can still change or show artifacts; this is not a guarantee that the entire head or person will remain unchanged. Test with varied, authorized photographs before describing the feature as production-ready.

## Deploy

1. Create a new Hugging Face Space using the Gradio SDK.
2. Select **ZeroGPU** hardware in Space settings.
3. Upload the contents of this directory to the Space repository root.
4. Wait for the Space to build and load the model.
5. Test with photographs you own or have explicit permission to use.
6. From this directory, run `python run_space_smoke.py --space-url https://YOUR-SPACE.hf.space --image ./your-photo.jpg` to verify a real hosted inference request. The selected photo is uploaded to the Space; only use a photo you are authorised to process.

## Important

- This is an experimental prototype, not a production service.
- Face preservation is a pixel-compositing safeguard for the central facial oval; it is not biometric identification or a guarantee of seamless blending.
- MediaPipe Face Landmarker is pinned to `mediapipe==0.10.21`; the Space uses Python 3.12.
- The Space receives uploaded photographs for processing. Do not upload sensitive images.
- Do not expose a private Space token in frontend code.
- ZeroGPU is quota-limited and may queue requests or be temporarily unavailable.
- The app offers fixed astronaut styles rather than unrestricted prompts.

## Connect it to the ASTRA website

After the Space is running, copy its public `*.hf.space` host into
`frontend-claude/ASTRA_NASA_frontend/config.js`:

```js
window.ASTRA_CONFIG = Object.freeze({
  apiBase: "https://YOUR-ASTRA-API.onrender.com",
  astronautStudioUrl: "https://YOUR-SPACE-HOST.hf.space"
});
```

The ASTRA Astronaut Studio navigation page embeds that public Space. Set `apiBase` to the deployed FastAPI origin as well. Add that frontend origin to the backend's `ASTRA_FRONTEND_ORIGINS` environment variable for CORS. This configuration is public frontend data only; never place an HF access token in it.
