"""Face-region preservation for ASTRA Astronaut Studio.

The generator edits the full image, then this module composites the detected
face oval from the user's original photo back over the generated result. This
is pixel preservation, not a biometric identity-recognition system.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

# Ordered MediaPipe Face Mesh face-oval contour (468-point face mesh).
FACE_OVAL_INDICES = (
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
    397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
    172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109,
)

FACE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)
FACE_MODEL_SHA256 = (
    "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
)


def validate_single_face(face_landmarks: Sequence[object]) -> object:
    """Require exactly one detected face; never silently pick a face in a group."""
    if not face_landmarks:
        raise ValueError(
            "We couldn't detect a clear face. Please upload a front-facing "
            "photo with your face fully visible."
        )
    if len(face_landmarks) != 1:
        raise ValueError(
            "Please upload a photograph containing only one visible person."
        )
    return face_landmarks[0]


def detect_single_face_landmarks(image: Image.Image, model_path: str):
    """Detect one face with the pinned MediaPipe Face Landmarker task."""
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

    faces = result.face_landmarks or []
    return validate_single_face(faces)


def build_face_mask(
    image_size: tuple[int, int],
    landmarks: Sequence[object],
    *,
    dilation_ratio: float = 0.012,
    feather_ratio: float = 0.008,
) -> Image.Image:
    """Create a softly feathered mask around the detected facial oval."""
    width, height = image_size
    if width < 1 or height < 1:
        raise ValueError("Image dimensions must be positive.")
    if len(landmarks) <= max(FACE_OVAL_INDICES):
        raise ValueError("Face landmarks are incomplete.")

    points: list[tuple[int, int]] = []
    for index in FACE_OVAL_INDICES:
        landmark = landmarks[index]
        x = int(round(float(landmark.x) * (width - 1)))
        y = int(round(float(landmark.y) * (height - 1)))
        points.append((min(width - 1, max(0, x)), min(height - 1, max(0, y))))

    mask = Image.new("L", image_size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)

    dilation = max(1, int(round(max(image_size) * dilation_ratio)))
    filter_size = dilation * 2 + 1
    if filter_size % 2 == 0:
        filter_size += 1
    mask = mask.filter(ImageFilter.MaxFilter(filter_size))

    feather = max(1.0, max(image_size) * feather_ratio)
    return mask.filter(ImageFilter.GaussianBlur(radius=feather))


def composite_original_face(
    original: Image.Image,
    generated: Image.Image,
    landmarks: Sequence[object],
) -> Image.Image:
    """Restore the original facial pixels over the generated astronaut image."""
    source = ImageOps.exif_transpose(original).convert("RGB")
    edited = generated.convert("RGB")
    if edited.size != source.size:
        edited = ImageOps.fit(
            edited,
            source.size,
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )

    mask = build_face_mask(source.size, landmarks)
    return Image.composite(source, edited, mask)
