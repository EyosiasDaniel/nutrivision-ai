from dataclasses import dataclass
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000
TARGET_SIZE = 512
FORMATS = {"JPEG", "PNG", "WEBP"}

class ImageValidationError(ValueError):
    pass

@dataclass(frozen=True)
class ProcessedImage:
    original_format: str
    original_width: int
    original_height: int
    width: int
    height: int
    jpeg: bytes

def preprocess_image(data: bytes) -> ProcessedImage:
    if not data or len(data) > MAX_BYTES:
        raise ImageValidationError("Image must be nonempty and at most 5 MiB.")
    try:
        with Image.open(BytesIO(data)) as source:
            fmt = source.format
            width, height = source.size
            if fmt not in FORMATS:
                raise ImageValidationError("Only JPEG, PNG and WebP are supported.")
            if width * height > MAX_PIXELS:
                raise ImageValidationError("Image exceeds 16 million pixels.")
            if getattr(source, "n_frames", 1) != 1:
                raise ImageValidationError("Animated images are not supported.")
            source.load()
            oriented = ImageOps.exif_transpose(source)
            rgba = oriented.convert("RGBA")
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
            rgb.thumbnail((TARGET_SIZE, TARGET_SIZE), Image.Resampling.LANCZOS)
            output = BytesIO()
            rgb.save(output, format="JPEG", quality=90)
            return ProcessedImage(fmt, width, height, rgb.width, rgb.height, output.getvalue())
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageValidationError("Invalid or unreadable image.") from exc
