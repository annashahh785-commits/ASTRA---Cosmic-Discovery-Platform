"""Pure image validation and preprocessing helpers for Astronaut Studio."""
from PIL import Image, ImageOps

MAX_SIDE = 1024
MAX_PIXELS = 20_000_000
MIN_SIDE = 64


def prepare_image(image: Image.Image) -> Image.Image:
    """Validate, orient, strip metadata, and normalise an uploaded photo.

    The original aspect ratio is retained; only a few edge pixels may be
    cropped to make dimensions compatible with the image model.
    """
    if not isinstance(image, Image.Image):
        raise ValueError("Upload a JPG, PNG or WebP photograph to continue.")

    if image.width < MIN_SIDE or image.height < MIN_SIDE:
        raise ValueError("Please use a larger photograph (at least 64 × 64 pixels).")
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("This photograph is too large. Please use an image under 20 megapixels.")

    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)

    # Rebuild from pixels so source EXIF and other metadata are not propagated.
    image = Image.frombytes("RGB", image.size, image.tobytes())

    width = max(MIN_SIDE, (image.width // 16) * 16)
    height = max(MIN_SIDE, (image.height // 16) * 16)
    left = max(0, (image.width - width) // 2)
    top = max(0, (image.height - height) // 2)
    return image.crop((left, top, left + width, top + height))
