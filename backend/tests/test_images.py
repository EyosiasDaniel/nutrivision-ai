from io import BytesIO
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app
from app.services import image_processor as processor

client = TestClient(app)

def image_bytes(fmt="PNG", size=(800, 400), mode="RGB", **kwargs):
    output = BytesIO()
    Image.new(mode, size).save(output, format=fmt, **kwargs)
    return output.getvalue()

@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_supported_formats(fmt):
    result = processor.preprocess_image(image_bytes(fmt))
    assert result.original_format == fmt
    assert (result.width, result.height) == (512, 256)
    with Image.open(BytesIO(result.jpeg)) as decoded:
        assert decoded.mode == "RGB"
        assert decoded.format == "JPEG"

def test_no_upscale():
    result = processor.preprocess_image(image_bytes(size=(32, 16)))
    assert (result.width, result.height) == (32, 16)

def test_alpha():
    result = processor.preprocess_image(image_bytes(size=(32, 32), mode="RGBA"))
    with Image.open(BytesIO(result.jpeg)) as decoded:
        assert decoded.getpixel((0, 0)) == (255, 255, 255)

def test_orientation_and_metadata():
    exif = Image.Exif()
    exif[274] = 6
    exif[315] = "Private author"
    result = processor.preprocess_image(image_bytes("JPEG", (80, 40), exif=exif))
    assert (result.width, result.height) == (40, 80)
    with Image.open(BytesIO(result.jpeg)) as decoded:
        assert not decoded.getexif()

@pytest.mark.parametrize("data", [b"", b"not an image", b"x" * (processor.MAX_BYTES + 1)])
def test_invalid_data(data):
    with pytest.raises(processor.ImageValidationError):
        processor.preprocess_image(data)

def test_pixel_limit(monkeypatch):
    monkeypatch.setattr(processor, "MAX_PIXELS", 100)
    with pytest.raises(processor.ImageValidationError):
        processor.preprocess_image(image_bytes(size=(20, 20)))

def test_unsupported_format():
    with pytest.raises(processor.ImageValidationError):
        processor.preprocess_image(image_bytes("GIF"))

def test_animated_png():
    output = BytesIO()
    Image.new("RGB", (16, 16), "red").save(output, format="PNG", save_all=True,
        append_images=[Image.new("RGB", (16, 16), "blue")], duration=100)
    with pytest.raises(processor.ImageValidationError):
        processor.preprocess_image(output.getvalue())

def test_upload_success():
    response = client.post("/api/v1/images/preprocess", files={"file": ("meal.png", image_bytes(), "image/png")})
    assert response.status_code == 200
    assert response.json()["width"] == 512
    assert response.json()["output_format"] == "JPEG"
    assert "jpeg" not in response.json()

@pytest.mark.parametrize("data,mime,status", [
    (b"invalid", "image/png", 422),
    (b"invalid", "text/plain", 415),
    (b"x" * (processor.MAX_BYTES + 1), "image/png", 413),
    (image_bytes(), "image/jpeg", 415),
])
def test_upload_errors(data, mime, status):
    response = client.post("/api/v1/images/preprocess", files={"file": ("meal", data, mime)})
    assert response.status_code == status

def test_missing_upload():
    assert client.post("/api/v1/images/preprocess").status_code == 422
