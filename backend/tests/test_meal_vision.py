from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app
from app import vision_routes
from app.services import meal_vision
from app.core.vision_config import VisionSettings
from app.schemas.meal_vision import MealObservation, MealVisionResponse

client = TestClient(app)

def upload():
    buffer = BytesIO()
    Image.new("RGB", (32, 32)).save(buffer, "PNG")
    return {"file": ("meal.png", buffer.getvalue(), "image/png")}

def observation():
    return MealObservation(status="food_detected", items=[
        {"name": "rice", "visible_ingredients": ["rice"],
         "possible_ingredients": [], "uncertainty": "Preparation unknown."}],
        limitations=["Portion unknown."])

@pytest.mark.parametrize("consent", ["false", "yes", "1", ""])
def test_consent_required(monkeypatch, consent):
    mock = MagicMock()
    monkeypatch.setattr(vision_routes, "analyze_meal", mock)
    response = client.post("/api/v1/foods/analyze", files=upload(),
                           data={"consent_to_external_processing": consent})
    assert response.status_code == 422
    mock.assert_not_called()

def test_success(monkeypatch):
    def fake(jpeg):
        assert jpeg.startswith(b"\xff\xd8")
        return MealVisionResponse(model="test", observation=observation(), warning="Confirm.")
    monkeypatch.setattr(vision_routes, "analyze_meal", fake)
    response = client.post("/api/v1/foods/analyze", files=upload(),
                           data={"consent_to_external_processing": "true"})
    assert response.status_code == 200
    assert response.json()["observation"]["items"][0]["name"] == "rice"

def test_invalid_image(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(vision_routes, "analyze_meal", mock)
    response = client.post("/api/v1/foods/analyze", files={"file": ("x.png", b"bad", "image/png")},
                           data={"consent_to_external_processing": "true"})
    assert response.status_code == 422
    mock.assert_not_called()

@pytest.mark.parametrize("status", [502, 503, 504])
def test_provider_failure(monkeypatch, status):
    monkeypatch.setattr(vision_routes, "analyze_meal", MagicMock(side_effect=meal_vision.VisionError(status, "Unavailable.")))
    assert client.post("/api/v1/foods/analyze", files=upload(),
        data={"consent_to_external_processing": "true"}).status_code == status

def test_missing_key(monkeypatch):
    monkeypatch.setattr(meal_vision, "get_settings", lambda: VisionSettings(""))
    with pytest.raises(meal_vision.VisionError) as exc:
        meal_vision.analyze_meal(b"image")
    assert exc.value.status_code == 503

@pytest.mark.parametrize("status,parsed,expected", [
    ("completed", observation(), None),
    ("incomplete", None, 502),
    ("completed", MealObservation(status="no_food_detected", items=observation().items, limitations=[]), 502),
])
def test_provider_contract(monkeypatch, status, parsed, expected):
    monkeypatch.setattr(meal_vision, "get_settings", lambda: VisionSettings("fake-key"))
    factory = MagicMock()
    provider = factory.return_value.__enter__.return_value
    provider.responses.parse.return_value = SimpleNamespace(status=status, output_parsed=parsed)
    monkeypatch.setattr(meal_vision, "OpenAI", factory)
    if expected:
        with pytest.raises(meal_vision.VisionError) as exc:
            meal_vision.analyze_meal(b"image")
        assert exc.value.status_code == expected
    else:
        assert meal_vision.analyze_meal(b"image").observation == parsed
    kwargs = provider.responses.parse.call_args.kwargs
    assert kwargs["store"] is False
    assert kwargs["text_format"] is MealObservation
    assert kwargs["input"][0]["content"][1]["image_url"] == "data:image/jpeg;base64,aW1hZ2U="
