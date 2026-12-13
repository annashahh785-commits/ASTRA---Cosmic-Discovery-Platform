"""Face/head preservation using bounded landmark alignment and pixel compositing."""
from __future__ import annotations

from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

FACE_OVAL_INDICES = (
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
    397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
    172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109,
)
ALIGNMENT_ANCHOR_INDICES = (33, 133, 362, 263, 1, 61, 291, 152)
FACE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)
FACE_MODEL_SHA256 = (
    "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
)


def validate_single_face(face_landmarks: Sequence[object]) -> object:
    if not face_landmarks:
        raise ValueError(
            "We couldn't detect a clear face. Please upload a front-facing "
            "photo with your face fully visible."
        )
    if len(face_landmarks) != 1:
        raise ValueError("Please upload a photograph containing only one visible person.")
    return face_landmarks[0]


def detect_single_face_landmarks(image: Image.Image, model_path: str):
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    rgb = np.asarray(image.convert("RGB")).copy()
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    options = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.IMAGE,
        num_faces=2,
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
    )
    with vision.FaceLandmarker.create_from_options(options) as landmarker:
        result = landmarker.detect(mp_image)
    return validate_single_face(result.face_landmarks or [])


def _points(size: tuple[int, int], landmarks: Sequence[object], indices: Sequence[int]) -> np.ndarray:
    width, height = size
    if len(landmarks) <= max(indices):
        raise ValueError("Face landmarks are incomplete.")
    return np.asarray(
        [(float(landmarks[i].x) * (width - 1),
          float(landmarks[i].y) * (height - 1)) for i in indices],
        dtype=np.float64,
    )


def estimate_similarity_transform(
    source_size: tuple[int, int],
    source_landmarks: Sequence[object],
    target_size: tuple[int, int],
    target_landmarks: Sequence[object],
) -> np.ndarray:
    """Map source pixels to target face position without non-rigid warping."""
    src = _points(source_size, source_landmarks, ALIGNMENT_ANCHOR_INDICES)
    dst = _points(target_size, target_landmarks, ALIGNMENT_ANCHOR_INDICES)
    src_mean, dst_mean = src.mean(axis=0), dst.mean(axis=0)
    src_c, dst_c = src - src_mean, dst - dst_mean
    u, singular, vt = np.linalg.svd(dst_c.T @ src_c)
    correction = np.eye(2)
    if np.linalg.det(u @ vt) < 0:
        correction[-1, -1] = -1.0
    rotation = u @ correction @ vt
    variance = float(np.sum(src_c ** 2))
    if variance <= 1e-8:
        raise ValueError("The detected face is too small to align reliably.")
    scale = float(np.sum(singular * np.diag(correction)) / variance)
    linear = scale * rotation
    translation = dst_mean - linear @ src_mean
    angle = abs(float(np.degrees(np.arctan2(rotation[1, 0], rotation[0, 0]))))
    if (not 0.55 <= scale <= 1.8 or angle > 35
            or np.linalg.norm(translation) > max(target_size) * 0.35):
        raise ValueError(
            "The generated portrait changed the head position or angle too "
            "much to preserve it cleanly. Please try generating again."
        )
    matrix = np.eye(3, dtype=np.float64)
    matrix[:2, :2], matrix[:2, 2] = linear, translation
    return matrix


def build_face_mask(
    image_size: tuple[int, int],
    landmarks: Sequence[object],
    *,
    dilation_ratio: float = 0.012,
    feather_ratio: float = 0.008,
) -> Image.Image:
    width, height = image_size
    if width < 1 or height < 1:
        raise ValueError("Image dimensions must be positive.")
    points = _points(image_size, landmarks, FACE_OVAL_INDICES)
    mask = Image.new("L", image_size, 0)
    ImageDraw.Draw(mask).polygon(
        [(int(round(x)), int(round(y))) for x, y in points], fill=255
    )
    dilation = max(1, int(round(max(image_size) * dilation_ratio)))
    mask = mask.filter(ImageFilter.MaxFilter(dilation * 2 + 1))
    return mask.filter(
        ImageFilter.GaussianBlur(max(1.0, max(image_size) * feather_ratio))
    )


def build_head_mask(
    image_size: tuple[int, int],
    landmarks: Sequence[object],
    *,
    feather_ratio: float = 0.014,
) -> Image.Image:
    """Protect facial features plus hairline and ears, not just the face oval."""
    points = _points(image_size, landmarks, FACE_OVAL_INDICES)
    x0, y0 = points.min(axis=0)
    x1, y1 = points.max(axis=0)
    fw, fh = max(1.0, x1 - x0), max(1.0, y1 - y0)
    bounds = (
        int(round(x0 - 0.22 * fw)), int(round(y0 - 0.42 * fh)),
        int(round(x1 + 0.22 * fw)), int(round(y1 + 0.10 * fh)),
    )
    head = Image.new("L", image_size, 0)
    ImageDraw.Draw(head).ellipse(bounds, fill=255)
    face = build_face_mask(
        image_size, landmarks, dilation_ratio=0.006, feather_ratio=0.004
    )
    mask = Image.fromarray(np.maximum(np.asarray(head), np.asarray(face)))
    return mask.filter(
        ImageFilter.GaussianBlur(max(1.0, max(image_size) * feather_ratio))
    )



def build_identity_reference(
    image: Image.Image,
    landmarks: Sequence[object],
    *,
    output_size: int = 512,
) -> Image.Image:
    """Create a square close-up reference of the same person's head."""
    source = ImageOps.exif_transpose(image).convert("RGB")
    points = _points(source.size, landmarks, FACE_OVAL_INDICES)
    x0, y0 = points.min(axis=0)
    x1, y1 = points.max(axis=0)
    face_width, face_height = max(1.0, x1 - x0), max(1.0, y1 - y0)

    side = int(round(max(face_width * 2.0, face_height * 1.85)))
    center_x = (x0 + x1) / 2.0
    center_y = (y0 + y1) / 2.0 - face_height * 0.08
    raw_left = int(round(center_x - side / 2))
    raw_top = int(round(center_y - side / 2))
    left, top = max(0, raw_left), max(0, raw_top)
    right = min(source.width, raw_left + side)
    bottom = min(source.height, raw_top + side)
    crop = source.crop((left, top, right, bottom))
    return ImageOps.pad(
        crop,
        (output_size, output_size),
        method=Image.Resampling.LANCZOS,
        color=(96, 103, 118),
        centering=(0.5, 0.5),
    )


def _warp_source(source: Image.Image, target_size: tuple[int, int], matrix: np.ndarray) -> Image.Image:
    inverse = np.linalg.inv(matrix)
    coeffs = tuple(float(v) for v in (
        inverse[0, 0], inverse[0, 1], inverse[0, 2],
        inverse[1, 0], inverse[1, 1], inverse[1, 2],
    ))
    return source.transform(
        target_size, Image.Transform.AFFINE, coeffs,
        resample=Image.Resampling.BICUBIC,
    )


def composite_original_head(
    original: Image.Image,
    generated: Image.Image,
    original_landmarks: Sequence[object],
    generated_landmarks: Sequence[object],
) -> Image.Image:
    """Align and restore the original head over the generated astronaut image."""
    source = ImageOps.exif_transpose(original).convert("RGB")
    edited = generated.convert("RGB")
    matrix = estimate_similarity_transform(
        source.size, original_landmarks, edited.size, generated_landmarks
    )
    aligned = _warp_source(source, edited.size, matrix)
    return Image.composite(aligned, edited, build_head_mask(edited.size, generated_landmarks))


def composite_original_face(
    original: Image.Image, generated: Image.Image, landmarks: Sequence[object]
) -> Image.Image:
    """Backward-compatible face-only helper."""
    source = ImageOps.exif_transpose(original).convert("RGB")
    edited = generated.convert("RGB")
    if edited.size != source.size:
        edited = ImageOps.fit(
            edited, source.size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
        )
    return Image.composite(source, edited, build_face_mask(source.size, landmarks))
