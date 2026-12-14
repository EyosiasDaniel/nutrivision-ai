from io import BytesIO
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app
from app import classification_routes as routes
from app.services.food_classifier import classify_food, ClassificationUnavailable

client = TestClient(app)

def upload():
    buffer = BytesIO()
    Image.new("RGB", (64, 32)).save(buffer, "PNG")
    return {"file": ("meal.png", buffer.getvalue(), "image/png")}

def test_classification(monkeypatch):
    def fake(jpeg, top_k):
        assert top_k == 2
        with Image.open(BytesIO(jpeg)) as image:
            assert image.format == "JPEG"
        return {"model": "test", "predictions": [
            {"label": "pizza", "confidence": 0.7},
            {"label": "lasagna", "confidence": 0.2}], "warning": "Confirm manually."}
    monkeypatch.setattr(routes, "classify_food", fake)
    response = client.post("/api/v1/foods/classify?top_k=2", files=upload())
    assert response.status_code == 200
    assert response.json()["predictions"][0]["label"] == "pizza"

@pytest.mark.parametrize("k", [0, 6])
def test_invalid_top_k(k):
    assert client.post(f"/api/v1/foods/classify?top_k={k}", files=upload()).status_code == 422

def test_invalid_image():
    assert client.post("/api/v1/foods/classify", files={"file": ("x.png", b"bad", "image/png")}).status_code == 422

def test_unavailable(monkeypatch):
    def fail(*args):
        raise ClassificationUnavailable("Model unavailable.")
    monkeypatch.setattr(routes, "classify_food", fail)
    assert client.post("/api/v1/foods/classify", files=upload()).status_code == 503

def test_missing_upload():
    assert client.post("/api/v1/foods/classify").status_code == 422

def test_service_invalid_k():
    with pytest.raises(ValueError):
        classify_food(b"", 0)
