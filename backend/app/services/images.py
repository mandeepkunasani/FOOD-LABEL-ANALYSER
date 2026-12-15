"""Validate uploads by content (not filename) and normalise them: fix rotation, strip EXIF/GPS,
resize and re-encode. Re-encoding also neutralises anything hidden in the original file."""
import io

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "HEIF": "image/heic", "MPO": "image/jpeg"}
Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard


class ImageError(ValueError):
    pass


def prepare(data: bytes, max_side_ai: int = 2000, max_side_store: int = 1200) -> tuple[bytes, bytes]:
    """Returns (jpeg_for_ai, jpeg_for_storage)."""
    try:
        img = Image.open(io.BytesIO(data))
        fmt = img.format
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ImageError("That file isn't a supported image. Upload a JPG, PNG or WebP photo.") from e
    if fmt not in ALLOWED:
        raise ImageError(f"Unsupported image format {fmt}. Use JPG, PNG or WebP.")
    img = ImageOps.exif_transpose(img).convert("RGB")
    if min(img.size) < 200:
        raise ImageError("The image is too small to read. Take a closer photo of the label.")

    def encode(side: int, quality: int) -> bytes:
        copy = img.copy()
        copy.thumbnail((side, side))
        buf = io.BytesIO()
        copy.save(buf, "JPEG", quality=quality, optimize=True)  # no EXIF written
        return buf.getvalue()

    return encode(max_side_ai, 88), encode(max_side_store, 78)
