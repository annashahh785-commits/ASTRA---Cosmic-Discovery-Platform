# ASTRA Astronaut Studio — Implementation Plan

## Product goal

Let a user upload a photograph and receive a photorealistic astronaut portrait while retaining the person's recognisable facial identity. This is an image-to-image transformation, not text-to-image generation and not a face pasted into a helmet template.

## Constraints and decisions

- First prototype: free Hugging Face ZeroGPU Space.
- No paid image API, paid GPU, or OpenAI image endpoint in the prototype.
- Keep image inference outside the existing ASTRA FastAPI/Render service. The main backend should orchestrate requests; the Hugging Face Space owns GPU inference.
- First model candidate: `black-forest-labs/FLUX.2-klein-4B`. It supports reference-image editing and is listed under Apache 2.0. Model choice remains provisional until identity-preservation tests pass.
- Do not promise exact identity preservation. Generative editing can alter facial details; communicate this limitation in the UI.
- No fine-tuning or face-LoRA training in the first release.

## Proposed architecture

1. ASTRA frontend: upload, preview, style selection, consent, progress, result preview, retry and delete.
2. ASTRA FastAPI: validate request, enforce file and request limits, issue a job/request ID, call the inference adapter, return result or a safe error.
3. Hugging Face Gradio ZeroGPU Space: load model once per worker where supported; request GPU only during inference; transform the submitted image.
4. Result handling: return an image result to the frontend without creating a permanent public gallery. Temporary files must be cleaned up on success, failure and timeout.

The inference adapter must be replaceable so the project can later move to another open model or a dedicated GPU without rewriting the UI or business logic.

## Initial user experience

- Upload one JPEG, PNG or WebP photograph.
- Show a local preview before upload.
- Explain that the image is sent to the selected inference host for processing.
- Choose one of a small number of prompt presets: Classic Astronaut, Mars Explorer, Orbital Mission.
- Keep the face unobstructed: clear visor / helmet open or portrait framing; avoid prompts that hide the face.
- Generate one image per request in the prototype.
- Show processing, queue, quota and failure states honestly.
- Let the user download the result and delete the temporary session image.

## Security and privacy requirements

- Set a conservative initial upload limit (for example, 8 MB) and allow only JPEG, PNG and WebP.
- Verify actual image decoding and dimensions; do not trust filename or client-provided MIME type.
- Re-encode accepted images to a safe normalized format and strip EXIF metadata before forwarding.
- Use random server-side filenames; never use user-supplied paths.
- Do not log image bytes, base64 payloads, private URLs, or personal image metadata.
- Do not persist uploaded photographs or generated results in the ASTRA database in the prototype.
- Delete temporary files on all code paths and apply a short maximum processing timeout.
- Keep any Hugging Face access token in server-side secrets only; never expose it in frontend JavaScript.
- Obtain clear user consent before sending a face photograph to Hugging Face. Explain that the Space operator / hosting platform processes the image.
- Add request throttling and a per-session limit to protect the free quota.
- Do not enable public image history or shared galleries.

## Identity-preservation evaluation

Before calling the feature ready, test a small, consented set of varied sample photographs. For each image, assess:
- recognisable facial identity and facial proportions;
- preservation of hairstyle, skin tone and distinguishing non-sensitive visual details;
- whether the astronaut suit/background changed without unnecessarily changing the face;
- artifacts around eyes, nose, mouth, hair and helmet edges;
- output consistency across repeated runs.

Record failures and tune prompts, image preprocessing, strength/conditioning settings where supported, and output resolution. Do not claim identity preservation based on one attractive sample. A user-visible note must state that results are generated and may not perfectly preserve identity.

## Delivery phases

### Phase 1 — Model feasibility
- Create a minimal ZeroGPU Gradio Space.
- Confirm the selected model loads and can perform reference-image editing on ZeroGPU.
- Measure queue time, GPU time, output quality and free quota behavior.
- Run identity-preservation tests before integrating with ASTRA.

### Phase 2 — Backend integration
- Add an isolated image-studio module and request/response schemas.
- Implement upload validation, metadata stripping, temporary-file lifecycle, timeouts, throttling and a provider adapter.
- Add tests for invalid files, oversized images, malformed images, provider timeouts and cleanup.
- Keep the inference Space URL and token in environment variables / deployment secrets.

### Phase 3 — Frontend experience
- Add the Astronaut Studio workspace to ASTRA.
- Implement upload preview, consent, style presets, progress, errors, result comparison and delete.
- Do not display fake progress or sample outputs as if they were generated.

### Phase 4 — Acceptance
- Verify the complete frontend → FastAPI → ZeroGPU → FastAPI → frontend flow.
- Test quota exhaustion, cold starts, queue delays, timeouts, repeated requests and privacy cleanup.
- Document free-tier limits and known model limitations.

## Important Hugging Face ZeroGPU constraints

- ZeroGPU Spaces use Gradio and dynamically allocate GPU resources.
- Free personal accounts in good standing (verified email, account older than 30 days) can host up to two ZeroGPU Spaces.
- Current documentation lists five GPU minutes per day for an authenticated free account and two minutes for unauthenticated use. Quota resets periodically; verify the live quota before each test rather than hard-coding a reset time.
- Default ZeroGPU allocation is a 48 GB slice of an RTX PRO 6000 Blackwell; xlarge is 96 GB and consumes twice the quota.
- API calls authenticated with the owner's token consume that account's quota. Do not put an owner token in the browser or let public visitors spend the owner's quota without an explicit access-control design.
- Verify per-visitor quota, queue behavior, and request-header forwarding before selecting the final ASTRA-to-Space integration pattern. Do not assume one shared unlimited free quota.
- ZeroGPU is suitable for a prototype, not a guarantee of always-available production inference.
- If the account is not eligible to host a ZeroGPU Space, stop and report the account requirement; do not switch to paid hardware automatically.

## Environment variables (planned)

- `ASTRA_IMAGE_STUDIO_PROVIDER` — provider selection, initially `huggingface_space`.
- `ASTRA_IMAGE_STUDIO_SPACE_URL` — server-side Gradio Space URL.
- `HF_TOKEN` — optional server-side token if required for the chosen Space visibility/API access.
- `ASTRA_IMAGE_MAX_UPLOAD_MB` — upload limit.
- `ASTRA_IMAGE_REQUEST_TIMEOUT_SECONDS` — provider timeout.

Never commit real tokens, credentials, or user photographs.
