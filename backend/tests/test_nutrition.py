import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import nutrition_service as svc

client = TestClient(app)

@pytest.fixture(autouse=True)
def clear_cache():
    svc._cache.clear()
    yield
    svc._cache.clear()

def food():
    return {"fdcId": 123, "description": "Rice, cooked", "dataType": "SR Legacy"}

def row(id, unit, amount):
    return {"nutrient": {"id": id, "unitName": unit}, "amount": amount}

def test_search(monkeypatch):
    calls = []
    def request(path, **kwargs):
        calls.append(kwargs)
        return {"foods": [food(), {**food(), "dataType": "Branded"}]}
    monkeypatch.setattr(svc, "_request", request)
    result = svc.search_food(" rice  cooked ", 5)
    assert result.query == "rice cooked"
    assert len(result.candidates) == 1
    result.candidates.clear()
    assert len(svc.search_food("rice cooked", 5).candidates) == 1
    assert len(calls) == 1
    assert calls[0]["body"]["pageSize"] == 5

def test_reference(monkeypatch):
    monkeypatch.setattr(svc, "_request", lambda *a, **k: {**food(), "foodNutrients": [
        row(1008, "kcal", 130), row(1003, "g", 2.7), row(1005, "g", 28),
        row(1004, "g", 0.3)]})
    result = svc.get_nutrition(123)
    assert result.basis_grams == 100
    assert result.calories_kcal == 130
    assert result.protein_g == 2.7
    assert result.carbohydrate_g == 28
    assert result.fat_g == 0.3
    assert result.source_url.endswith("/123/nutrients")

@pytest.mark.parametrize("amount", [-1, float("nan"), float("inf"), None, True, "5"])
def test_invalid_nutrient(amount):
    assert svc._nutrient([row(1003, "g", amount)], [1003], "G") is None

def test_energy_fallback():
    assert svc._nutrient([row(1008, "kJ", 500), row(2048, "kcal", 120)], [1008, 2048], "KCAL") == 120

def test_missing_not_zero(monkeypatch):
    monkeypatch.setattr(svc, "_request", lambda *a, **k: {**food(), "foodNutrients": [row(1004, "g", 0)]})
    result = svc.get_nutrition(123)
    assert result.fat_g == 0
    assert result.protein_g is None

def test_unsupported_type(monkeypatch):
    monkeypatch.setattr(svc, "_request", lambda *a, **k: {**food(), "dataType": "Branded", "foodNutrients": []})
    assert client.get("/api/v1/nutrition/foods/123").status_code == 422

def test_mismatched_id(monkeypatch):
    monkeypatch.setattr(svc, "_request", lambda *a, **k: {**food(), "fdcId": 456, "foodNutrients": []})
    assert client.get("/api/v1/nutrition/foods/123").status_code == 502

def test_search_route(monkeypatch):
    monkeypatch.setattr(svc, "_request", lambda *a, **k: {"foods": [food()]})
    response = client.get("/api/v1/nutrition/search", params={"q": "rice"})
    assert response.status_code == 200
    assert response.json()["candidates"][0]["fdc_id"] == 123

@pytest.mark.parametrize("url", ["/api/v1/nutrition/search?q=%20", "/api/v1/nutrition/search?q=rice&limit=21", "/api/v1/nutrition/foods/0"])
def test_validation(url):
    assert client.get(url).status_code == 422

@pytest.mark.parametrize("status", [404, 502, 503, 504])
def test_provider_error(monkeypatch, status):
    def fail(*a, **k):
        raise svc.NutritionError(status, "Unavailable.")
    monkeypatch.setattr(svc, "_request", fail)
    assert client.get("/api/v1/nutrition/foods/123").status_code == status

def test_missing_key(monkeypatch):
    monkeypatch.setattr(svc, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("USDA_API_KEY", raising=False)
    with pytest.raises(svc.NutritionError) as exc:
        svc._request("/food/123")
    assert exc.value.status_code == 503
