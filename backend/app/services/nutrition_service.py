import math
import os
from pathlib import Path
from threading import Lock
from time import monotonic
from collections import OrderedDict
import httpx
from dotenv import load_dotenv
from app.schemas.nutrition import FoodCandidate, FoodSearch, NutritionReference

BASE = "https://api.nal.usda.gov/fdc/v1"
DATA_TYPES = ["Foundation", "SR Legacy", "Survey (FNDDS)"]
_cache = OrderedDict()
_lock = Lock()
TTL = 900
MAX_CACHE = 128

class NutritionError(RuntimeError):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code

def _request(path, *, params=None, body=None):
    load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)
    key = os.getenv("USDA_API_KEY", "").strip()
    if not key:
        raise NutritionError(503, "USDA API key is not configured.")
    try:
        with httpx.Client(timeout=15, follow_redirects=False) as client:
            response = client.request("POST" if body is not None else "GET",
                BASE + path, params={**(params or {}), "api_key": key}, json=body)
            if response.status_code == 404:
                raise NutritionError(404, "Food reference not found.")
            if response.status_code in (401, 403, 429):
                raise NutritionError(503, "USDA credentials or quota unavailable.")
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Unexpected response")
            return data
    except httpx.TimeoutException:
        raise NutritionError(504, "USDA request timed out.") from None
    except (httpx.HTTPError, ValueError):
        raise NutritionError(502, "USDA request failed.") from None

def _cached(key, loader):
    with _lock:
        entry = _cache.get(key)
        if entry and monotonic() - entry[0] < TTL:
            _cache.move_to_end(key)
            return entry[1].model_copy(deep=True)
        _cache.pop(key, None)
    value = loader()
    with _lock:
        _cache[key] = (monotonic(), value)
        _cache.move_to_end(key)
        while len(_cache) > MAX_CACHE:
            _cache.popitem(last=False)
    return value.model_copy(deep=True)

def _candidate(food):
    return FoodCandidate(fdc_id=food["fdcId"], description=food["description"],
        data_type=food["dataType"], brand=food.get("brandOwner"))

def search_food(query: str, limit: int = 10) -> FoodSearch:
    query = " ".join(query.split())
    if not 1 <= len(query) <= 100 or not 1 <= limit <= 20:
        raise ValueError("Invalid search parameters.")
    def load():
        raw = _request("/foods/search", body={"query": query, "pageSize": limit,
            "dataType": DATA_TYPES})
        try:
            foods = raw["foods"]
            return FoodSearch(query=query, candidates=[_candidate(f) for f in foods
                if f.get("dataType") in DATA_TYPES][:limit])
        except (KeyError, TypeError, ValueError, AttributeError):
            raise NutritionError(502, "Invalid USDA search response.") from None
    return _cached(("search", query, limit), load)

def _nutrient(rows, ids, unit):
    for nutrient_id in ids:
        for row in rows:
            nutrient = row.get("nutrient") or {}
            if nutrient.get("id") != nutrient_id or str(nutrient.get("unitName", "")).upper() != unit:
                continue
            amount = row.get("amount")
            if isinstance(amount, (int, float)) and not isinstance(amount, bool) and math.isfinite(amount) and amount >= 0:
                return float(amount)
    return None

def get_nutrition(fdc_id: int) -> NutritionReference:
    if fdc_id <= 0:
        raise ValueError("Invalid FDC ID.")
    def load():
        raw = _request(f"/food/{fdc_id}")
        try:
            food = _candidate(raw)
            if food.fdc_id != fdc_id:
                raise ValueError("Mismatched ID")
            if food.data_type not in DATA_TYPES:
                raise NutritionError(422, "Only supported generic USDA food types are accepted.")
            rows = raw["foodNutrients"]
            if not isinstance(rows, list):
                raise ValueError("Invalid nutrients")
            return NutritionReference(food=food,
                calories_kcal=_nutrient(rows, [1008, 2048, 2047], "KCAL"),
                protein_g=_nutrient(rows, [1003], "G"),
                carbohydrate_g=_nutrient(rows, [1005], "G"),
                fat_g=_nutrient(rows, [1004], "G"),
                source_url=f"https://fdc.nal.usda.gov/food-details/{fdc_id}/nutrients")
        except (KeyError, TypeError, ValueError, AttributeError):
            raise NutritionError(502, "Invalid USDA nutrient response.") from None
    return _cached(("food", fdc_id), load)
