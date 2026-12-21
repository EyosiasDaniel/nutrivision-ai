"""Offline tests for the actual nutrition router, with synthetic USDA references."""
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.nutrition_routes import router
from app.schemas.nutrition import FoodCandidate, NutritionReference
from app.services.nutrition_service import NutritionError

app = FastAPI()
app.include_router(router)
URL = "/api/v1/nutrition/meal"


def reference(fdc_id=123, **overrides):
    data = dict(
        food=FoodCandidate(fdc_id=fdc_id, description="Synthetic food", data_type="Foundation"),
        calories_kcal=100, protein_g=10, carbohydrate_g=20, fat_g=0,
        source_url=f"https://fdc.nal.usda.gov/food-details/{fdc_id}/nutrients",
    )
    data.update(overrides)
    return NutritionReference(**data)


class MealNutritionTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        patcher = patch("app.services.nutrition_service.get_nutrition")
        self.lookup = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.client.close)
        self.lookup.side_effect = reference

    def post(self, *items):
        return self.client.post(URL, json={"items": list(items)})

    def test_scale_and_provenance(self):
        result = self.post({"fdc_id": 123, "grams": 150})
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["total_grams"], 150)
        self.assertEqual(data["totals"], {
            "calories_kcal": 150, "protein_g": 15, "carbohydrate_g": 30, "fat_g": 0,
        })
        self.assertEqual(data["portions"][0]["reference"]["basis_grams"], 100)
        self.assertTrue(data["portions"][0]["reference"]["source_url"].endswith("/123/nutrients"))
        self.assertTrue(data["is_complete"])
        self.lookup.assert_called_once_with(123)

    def test_multiple_foods(self):
        result = self.post({"fdc_id": 123, "grams": 75}, {"fdc_id": 456, "grams": 125})
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["totals"]["protein_g"], 20)
        self.assertEqual(data["total_grams"], 200)
        self.assertEqual([p["reference"]["food"]["fdc_id"] for p in data["portions"]], [123, 456])

    def test_duplicate_ids_resolved_once_but_both_portions_count(self):
        result = self.post({"fdc_id": 123, "grams": 50}, {"fdc_id": 123, "grams": 75})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["totals"]["calories_kcal"], 125)
        self.lookup.assert_called_once_with(123)

    def test_missing_nutrient_is_not_a_partial_total(self):
        self.lookup.side_effect = lambda fdc_id: reference(
            fdc_id, protein_g=None if fdc_id == 456 else 10
        )
        result = self.post({"fdc_id": 123, "grams": 100}, {"fdc_id": 456, "grams": 100})
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertIsNone(data["totals"]["protein_g"])
        self.assertEqual(data["totals"]["fat_g"], 0)
        self.assertEqual(data["missing_nutrients"], ["protein_g"])
        self.assertEqual(data["portions"][1]["missing_nutrients"], ["protein_g"])
        self.assertFalse(data["is_complete"])

    def test_total_uses_unrounded_portions(self):
        self.lookup.side_effect = lambda fdc_id: reference(fdc_id, protein_g=1)
        item = {"fdc_id": 123, "grams": 0.4}
        result = self.post(item, item, item)
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["portions"][0]["estimated_nutrients"]["protein_g"], 0)
        self.assertEqual(data["totals"]["protein_g"], 0.01)

    def test_invalid_inputs_never_call_provider(self):
        valid = {"fdc_id": 123, "grams": 100}
        bad_payloads = [
            {}, {"items": []}, {"items": [valid] * 11}, {"items": [valid], "goal": "extra"},
            *({"items": [{**valid, "grams": grams}]} for grams in (0, -1, 10001, True, "100", None)),
            *({"items": [{**valid, "fdc_id": fdc_id}]} for fdc_id in (0, -1, 2147483648, True, "123", 1.5)),
            {"items": [{"fdc_id": 123}]}, {"items": [{**valid, "calories_kcal": 1}]},
        ]
        for payload in bad_payloads:
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post(URL, json=payload).status_code, 422)
        self.lookup.assert_not_called()

    def test_provider_failure_returns_no_partial_meal(self):
        for status in (404, 422, 502, 503, 504):
            with self.subTest(status=status):
                self.lookup.side_effect = [reference(), NutritionError(status, "Unavailable.")]
                result = self.post({"fdc_id": 123, "grams": 100}, {"fdc_id": 456, "grams": 100})
                self.assertEqual(result.status_code, status)
                self.assertEqual(result.json(), {"detail": "Unavailable."})

    def test_unexpected_reference_basis(self):
        self.lookup.side_effect = lambda fdc_id: reference(fdc_id, basis_grams=1)
        self.assertEqual(self.post({"fdc_id": 123, "grams": 100}).status_code, 502)

    def test_unexpected_reference_id(self):
        self.lookup.side_effect = lambda fdc_id: reference(456)
        self.assertEqual(self.post({"fdc_id": 123, "grams": 100}).status_code, 502)

    def test_overflow_rejected(self):
        self.lookup.side_effect = lambda fdc_id: reference(fdc_id, calories_kcal=1e308)
        self.assertEqual(self.post({"fdc_id": 123, "grams": 10000}).status_code, 502)


if __name__ == "__main__":
    unittest.main()
