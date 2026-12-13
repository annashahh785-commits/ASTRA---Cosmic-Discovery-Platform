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
  astronautStudioUrl: "https://YOUR-SPACE-HOST.hf.space"
});
```

The ASTRA Astronaut Studio navigation page embeds that public Space. This
configuration is public frontend data only; never place an HF access token in it.
