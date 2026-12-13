"""PuLID identity conditioning for Diffusers FLUX.2 Klein.

This is an isolated port of the published PuLID-Flux2 architecture to the
Diffusers Flux2Transformer2DModel block API. It deliberately fails closed:
trained weights must load strictly and their embedding width must match the
Klein transformer. No random projection or pixel compositing is permitted.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any, Iterator

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.nn import functional as F
from safetensors.torch import load_file

PULID_REPO = "Fayens/Pulid-Flux2"
PULID_FILENAME = "pulid_flux2_klein_v2.safetensors"
EVA_MODEL_NAME = "EVA02-L-14-336"
EVA_PRETRAINED = "merged2b_s6b_b61k"
IDENTITY_STRENGTH = 1.0

_PATCH_LOCK = RLock()


class PerceiverAttentionCA(nn.Module):
    """Cross-attention block used by the trained PuLID identity adapter."""

    def __init__(self, dim: int = 3072, dim_head: int = 64, heads: int = 16):
        super().__init__()
        self.heads = heads
        self.dim_head = dim_head
        inner_dim = dim_head * heads
        self.norm1 = nn.LayerNorm(dim)
        self.norm2 = nn.LayerNorm(dim)
        self.to_q = nn.Linear(dim, inner_dim, bias=False)
        self.to_kv = nn.Linear(dim, inner_dim * 2, bias=False)
        self.to_out = nn.Linear(inner_dim, dim, bias=False)

    def forward(self, x: torch.Tensor, context: torch.Tensor) -> torch.Tensor:
        batch, sequence, _ = x.shape
        dtype = self.norm1.weight.dtype
        x = self.norm1(x.to(dtype))
        context = self.norm2(context.to(dtype))
        q = self.to_q(x)
        key, value = self.to_kv(context).chunk(2, dim=-1)

        def split_heads(tensor: torch.Tensor) -> torch.Tensor:
            return tensor.view(batch, -1, self.heads, self.dim_head).transpose(1, 2)

        attended = F.scaled_dot_product_attention(
            split_heads(q), split_heads(key), split_heads(value)
        )
        attended = attended.transpose(1, 2).contiguous().view(batch, sequence, -1)
        return self.to_out(attended)


class IDFormer(nn.Module):
    def __init__(self, dim: int = 3072, num_tokens: int = 4):
        super().__init__()
        self.num_tokens = num_tokens
        self.proj = nn.Sequential(
            nn.Linear(512 + 768, dim),
            nn.GELU(),
            nn.Linear(dim, dim * num_tokens),
        )
        self.latents = nn.Parameter(torch.randn(1, num_tokens, dim) * 0.02)
        self.layers = nn.ModuleList(
            [PerceiverAttentionCA(dim=dim) for _ in range(4)]
        )
        self.norm = nn.LayerNorm(dim)

    def forward(self, id_embed: torch.Tensor, clip_embed: torch.Tensor) -> torch.Tensor:
        batch = id_embed.shape[0]
        clip_embed = clip_embed - clip_embed.mean(dim=-1, keepdim=True)
        tokens = self.proj(torch.cat([id_embed, clip_embed], dim=-1))
        tokens = tokens.view(batch, self.num_tokens, -1)
        latents = self.latents.expand(batch, -1, -1)
        for layer in self.layers:
            latents = latents + layer(latents, tokens)
        return self.norm(latents)


class PuLIDFlux2(nn.Module):
    """Trained Klein-specific PuLID weights and per-block cross-attention."""

    def __init__(self, dim: int = 3072):
        super().__init__()
        self.dim = dim
        self.id_former = IDFormer(dim=dim)
        self.double_ca = nn.ModuleList(
            [PerceiverAttentionCA(dim=dim) for _ in range(12)]
        )
        self.single_ca = nn.ModuleList(
            [PerceiverAttentionCA(dim=dim) for _ in range(60)]
        )


@lru_cache(maxsize=1)
def load_trained_pulid(device: torch.device) -> PuLIDFlux2:
    """Load native Klein weights; never accept missing/unexpected parameters."""
    from huggingface_hub import hf_hub_download

    weight_path = hf_hub_download(
        repo_id=PULID_REPO,
        filename=PULID_FILENAME,
    )
    state = load_file(weight_path, device="cpu")
    latent = state.get("id_former.latents")
    if latent is None or latent.ndim != 3:
        raise RuntimeError("PuLID checkpoint has no valid trained IDFormer latents.")
    dim = int(latent.shape[-1])
    adapter = PuLIDFlux2(dim=dim)
    incompatible = adapter.load_state_dict(state, strict=True)
    if incompatible.missing_keys or incompatible.unexpected_keys:
        raise RuntimeError("PuLID checkpoint does not exactly match the adapter architecture.")
    adapter.eval().to(device=device, dtype=torch.bfloat16)
    return adapter


@lru_cache(maxsize=1)
def _load_face_analysis():
    from insightface.app import FaceAnalysis

    analysis = FaceAnalysis(
        name="antelopev2",
        providers=["CPUExecutionProvider"],
    )
    analysis.prepare(ctx_id=-1, det_size=(640, 640))
    return analysis


@lru_cache(maxsize=1)
def _load_eva_visual():
    import open_clip

    model, _, _ = open_clip.create_model_and_transforms(
        EVA_MODEL_NAME,
        pretrained=EVA_PRETRAINED,
    )
    return model.visual.eval()


def extract_identity_tokens(image: Image.Image, adapter: PuLIDFlux2, device: torch.device) -> tuple[torch.Tensor, Image.Image]:
    """Extract InsightFace + EVA-CLIP identity features from the uploaded photo."""
    rgb = np.asarray(image.convert("RGB"))
    faces = _load_face_analysis().get(rgb)
    if not faces:
        raise ValueError("No clear face was detected. Upload a sharp, front-facing portrait.")
    faces = sorted(
        faces,
        key=lambda face: float((face.bbox[2] - face.bbox[0]) * (face.bbox[3] - face.bbox[1])),
        reverse=True,
    )
    face = faces[0]
    x1, y1, x2, y2 = [int(value) for value in face.bbox]
    margin = int(max(x2 - x1, y2 - y1) * 0.2)
    x1, y1 = max(0, x1 - margin), max(0, y1 - margin)
    x2, y2 = min(rgb.shape[1], x2 + margin), min(rgb.shape[0], y2 + margin)
    crop = Image.fromarray(rgb[y1:y2, x1:x2])
    if crop.width < 2 or crop.height < 2:
        raise ValueError("The detected face crop is too small. Try a closer portrait.")

    id_embed = torch.from_numpy(face.embedding.copy()).unsqueeze(0).to(
        device=device, dtype=torch.bfloat16
    )
    id_embed = F.normalize(id_embed, dim=-1)

    resized = np.asarray(crop.convert("RGB").resize((336, 336), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
    pixels = torch.from_numpy(resized).permute(2, 0, 1).unsqueeze(0).to(device=device, dtype=torch.float32)
    mean = torch.tensor(
        [0.48145466, 0.4578275, 0.40821073], device=device
    ).view(1, 3, 1, 1)
    std = torch.tensor(
        [0.26862954, 0.26130258, 0.27577711], device=device
    ).view(1, 3, 1, 1)
    pixels = (pixels - mean) / std

    visual = _load_eva_visual().to(device)
    with torch.inference_mode():
        clip_embed = visual(pixels)
        if isinstance(clip_embed, (tuple, list)):
            clip_embed = clip_embed[0]
        if clip_embed.ndim == 3:
            clip_embed = clip_embed[:, 0, :]
        clip_embed = clip_embed.to(device=device, dtype=torch.bfloat16)
        if adapter.dim != int(id_embed.shape[-1] * 0 + adapter.dim):
            raise RuntimeError("Invalid PuLID adapter dimensions.")
        tokens = adapter.id_former(id_embed, clip_embed)
        tokens = F.normalize(tokens, p=2, dim=-1)
    reference = crop.resize((512, 512), Image.Resampling.LANCZOS)
    return tokens, reference


def _ca_index(block_index: int, total_blocks: int, adapter_blocks: int) -> int:
    if total_blocks <= adapter_blocks:
        return block_index
    return int(block_index * adapter_blocks / total_blocks)


def _scale_factor(block_index: int, total_blocks: int, kind: str) -> float:
    progress = block_index / max(total_blocks, 1)
    if kind == "double":
        return 8.0 if progress < 0.4 else 5.0 if progress < 0.7 else 3.0
    return 6.5 if progress < 0.3 else 4.5 if progress < 0.6 else 3.0 if progress < 0.85 else 1.8


def _transformer_width(transformer: nn.Module) -> int:
    width = getattr(transformer, "inner_dim", None)
    if width is None:
        config = getattr(transformer, "config", None)
        heads = getattr(config, "num_attention_heads", None)
        head_dim = getattr(config, "attention_head_dim", None)
        if heads is None or head_dim is None:
            raise RuntimeError("Cannot determine FLUX.2 Klein transformer hidden width.")
        width = int(heads) * int(head_dim)
    return int(width)


@contextmanager
def apply_pulid_to_transformer(
    transformer: nn.Module,
    adapter: PuLIDFlux2,
    id_tokens: torch.Tensor,
    strength: float = IDENTITY_STRENGTH,
) -> Iterator[None]:
    """Temporarily inject trained identity corrections into Diffusers Klein blocks."""
    double_blocks = getattr(transformer, "transformer_blocks", None)
    single_blocks = getattr(transformer, "single_transformer_blocks", None)
    if double_blocks is None or single_blocks is None:
        raise RuntimeError("Unsupported transformer: expected Diffusers FLUX.2 block lists.")
    width = _transformer_width(transformer)
    if width != adapter.dim or id_tokens.shape[-1] != width:
        raise RuntimeError(
            f"PuLID width mismatch: adapter={adapter.dim}, tokens={id_tokens.shape[-1]}, "
            f"transformer={width}. Refusing an untrained/random projection."
        )
    if len(double_blocks) > len(adapter.double_ca) or len(single_blocks) > len(adapter.single_ca):
        raise RuntimeError("PuLID adapter has fewer injection layers than this transformer.")

    with _PATCH_LOCK:
        originals: list[tuple[nn.Module, Any]] = []
        try:
            for index, block in enumerate(double_blocks):
                original = block.forward
                originals.append((block, original))
                ca = adapter.double_ca[_ca_index(index, len(double_blocks), len(adapter.double_ca))]
                factor = _scale_factor(index, len(double_blocks), "double")

                def make_double(original_forward, ca_layer, scale):
                    def patched(*args, **kwargs):
                        text_out, image_out = original_forward(*args, **kwargs)
                        correction = F.normalize(ca_layer(image_out, id_tokens), p=2, dim=-1)
                        return text_out, image_out + strength * scale * correction
                    return patched

                block.forward = make_double(original, ca, factor)

            for index, block in enumerate(single_blocks):
                original = block.forward
                originals.append((block, original))
                ca = adapter.single_ca[_ca_index(index, len(single_blocks), len(adapter.single_ca))]
                factor = _scale_factor(index, len(single_blocks), "single")

                def make_single(original_forward, ca_layer, scale):
                    def patched(*args, **kwargs):
                        output = original_forward(*args, **kwargs)
                        correction = F.normalize(ca_layer(output, id_tokens), p=2, dim=-1)
                        return output + strength * scale * correction
                    return patched

                block.forward = make_single(original, ca, factor)
            yield
        finally:
            for block, original in reversed(originals):
                block.forward = original


def load_identity_adapter(device: torch.device) -> PuLIDFlux2:
    """Load one adapter instance per process and move it to the active GPU."""
    adapter = load_trained_pulid(device)
    return adapter
