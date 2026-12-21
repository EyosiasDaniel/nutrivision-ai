"""Offline CRUD and privacy checks using a temporary SQLite database."""
from contextlib import closing
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.history_routes import get_history_store, router
from app.nutrition_routes import router as nutrition_router
from app.schemas.nutrition import FoodCandidate, NutritionReference
from app.services.meal_history_service import MealHistoryStore
from app.services.nutrition_service import NutritionError

URL = "/api/v1/history/meals"


def reference(fdc_id: int) -> NutritionReference:
    return NutritionReference(
        food=FoodCandidate(fdc_id=fdc_id, description="Synthetic food", data_type="Foundation"),
        calories_kcal=100, protein_g=None, carbohydrate_g=20, fat_g=0,
        source_url=f"https://fdc.nal.usda.gov/food-details/{fdc_id}/nutrients",
    )


class MealHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.store = MealHistoryStore(self.path)
        self.app = FastAPI()
        self.app.include_router(router)
        self.app.include_router(nutrition_router)
        self.app.dependency_overrides[get_history_store] = lambda: self.store
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        patcher = patch("app.services.nutrition_service.get_nutrition", side_effect=reference)
        self.lookup = patcher.start()
        self.addCleanup(patcher.stop)

    def payload(self, **kwargs):
        return {
            "items": [{"fdc_id": 123, "grams": 150}],
            "save_to_history": True,
            "label": "Lunch",
            "consumed_at": "2026-12-20T12:00:00-05:00",
            **kwargs,
        }

    def create(self, **kwargs):
        response = self.client.post(URL, json=self.payload(**kwargs))
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_calculation_remains_stateless(self):
        response = self.client.post("/api/v1/nutrition/meal", json={"items": [{"fdc_id": 123, "grams": 150}]})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.path.exists())

    def test_create_persists_snapshot_and_missing_values(self):
        meal = self.create()
        self.assertTrue(self.path.exists())
        self.assertEqual(meal["label"], "Lunch")
        self.assertEqual(meal["nutrition"]["totals"]["calories_kcal"], 150)
        self.assertIsNone(meal["nutrition"]["totals"]["protein_g"])
        self.assertEqual(meal["nutrition"]["totals"]["fat_g"], 0)
        self.assertEqual(meal["consumed_at"], "2026-12-20T17:00:00Z")
        self.assertEqual(meal["created_at"], meal["updated_at"])

    def test_read_survives_new_store_and_needs_no_provider(self):
        meal = self.create()
        self.app.dependency_overrides[get_history_store] = lambda: MealHistoryStore(self.path)
        self.lookup.reset_mock()
        self.assertEqual(self.client.get(f"{URL}/{meal['id']}").json(), meal)
        self.assertEqual(self.client.get(URL).json()["meals"], [meal])
        self.lookup.assert_not_called()

    def test_list_sorted_and_paginated(self):
        older = self.create(label="Older")
        newer = self.create(label="Newer", consumed_at="2026-12-21T12:00:00Z")
        page = self.client.get(URL, params={"limit": 1}).json()
        self.assertEqual(page["meals"], [newer])
        self.assertTrue(page["has_more"])
        page = self.client.get(URL, params={"limit": 1, "offset": 1}).json()
        self.assertEqual(page["meals"], [older])
        self.assertFalse(page["has_more"])

    def test_update_recalculates_and_preserves_identity(self):
        meal = self.create()
        response = self.client.put(f"{URL}/{meal['id']}", json=self.payload(
            label="Updated", items=[{"fdc_id": 456, "grams": 75}],
        ))
        self.assertEqual(response.status_code, 200)
        updated = response.json()
        self.assertEqual(updated["id"], meal["id"])
        self.assertEqual(updated["created_at"], meal["created_at"])
        self.assertNotEqual(updated["updated_at"], meal["updated_at"])
        self.assertEqual(updated["label"], "Updated")
        self.assertEqual(updated["nutrition"]["totals"]["calories_kcal"], 75)

    def test_delete_and_repeat_delete(self):
        meal = self.create()
        url = f"{URL}/{meal['id']}"
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.get(URL).json()["meals"], [])

    def test_explicit_consent_required_before_lookup_or_storage(self):
        for value in (False, "true", 1, None):
            with self.subTest(value=value):
                self.assertEqual(self.client.post(URL, json=self.payload(save_to_history=value)).status_code, 422)
        payload = self.payload()
        del payload["save_to_history"]
        self.assertEqual(self.client.post(URL, json=payload).status_code, 422)
        self.lookup.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_invalid_inputs(self):
        for kwargs in ({"label": " "}, {"label": "x" * 81}, {"consumed_at": "2026-12-20T12:00:00"}, {"consumed_at": 123},
                       {"items": []}, {"totals": {}}, {"items": [{"fdc_id": 123, "grams": -5}]}):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.client.post(URL, json=self.payload(**kwargs)).status_code, 422)
        self.lookup.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_unknown_id_and_pagination_validation(self):
        url = f"{URL}/{uuid4()}"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.put(url, json=self.payload()).status_code, 404)
        self.assertEqual(self.client.get(f"{URL}/bad-id").status_code, 422)
        self.assertEqual(self.client.get(URL, params={"limit": 51}).status_code, 422)
        self.assertEqual(self.client.get(URL, params={"offset": -1}).status_code, 422)
        self.lookup.assert_not_called()

    def test_provider_failure_does_not_save_or_replace(self):
        self.lookup.side_effect = NutritionError(503, "Unavailable.")
        self.assertEqual(self.client.post(URL, json=self.payload()).status_code, 503)
        self.assertFalse(self.path.exists())
        self.lookup.side_effect = reference
        meal = self.create()
        self.lookup.side_effect = NutritionError(504, "Unavailable.")
        url = f"{URL}/{meal['id']}"
        self.assertEqual(self.client.put(url, json=self.payload(label="Not saved")).status_code, 504)
        self.assertEqual(self.client.get(url).json(), meal)

    def test_disabled_by_default(self):
        self.app.dependency_overrides.clear()
        with patch.dict(os.environ, {"NUTRIVISION_HISTORY_ENABLED": "false"}), patch("app.core.database.load_dotenv"):
            self.assertEqual(self.client.get(URL).status_code, 503)
            self.assertEqual(self.client.post(URL, json=self.payload()).status_code, 503)
        self.lookup.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_storage_error_is_sanitized(self):
        self.store.path = self.path.parent  # SQLite cannot open a directory as a database.
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Local meal history is unavailable."})

    def test_corrupt_snapshot_is_sanitized(self):
        meal = self.create()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE meals SET nutrition_json = ? WHERE id = ?", ("invalid", meal["id"]))
        response = self.client.get(f"{URL}/{meal['id']}")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Local meal history is unavailable."})

    def test_label_is_treated_as_data_not_sql(self):
        label = "Lunch'); DROP TABLE meals; --"
        meal = self.create(label=label)
        self.assertEqual(self.client.get(f"{URL}/{meal['id']}").json()["label"], label)
        self.assertEqual(len(self.client.get(URL).json()["meals"]), 1)


if __name__ == "__main__":
    unittest.main()
