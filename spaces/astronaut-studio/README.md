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

`black-forest-labs/FLUX.2-klein-4B` (Apache-2.0). It supports image editing, but it does **not** guarantee exact facial identity preservation. Evaluate outputs before describing the feature as identity-preserving.

## Deploy

1. Create a new Hugging Face Space using the Gradio SDK.
2. Select **ZeroGPU** hardware in Space settings.
3. Upload the contents of this directory to the Space repository root.
4. Wait for the Space to build and load the model.
5. Test with photographs you own or have explicit permission to use.
6. From this directory, run `python run_space_smoke.py --space-url https://YOUR-SPACE.hf.space --image ./your-photo.jpg` to verify a real hosted inference request. The selected photo is uploaded to the Space; only use a photo you are authorised to process.

## Important

- This is an experimental prototype, not a production service.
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
