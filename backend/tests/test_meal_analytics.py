"""Offline analytics integration tests with temporary SQLite and mocked USDA."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analytics_routes import router as analytics_router
from app.history_routes import get_history_store, router as history_router
from app.schemas.nutrition import FoodCandidate, NutritionReference
from app.services.meal_history_service import MealHistoryStore

URL = "/api/v1/history/analytics"
HISTORY = "/api/v1/history/meals"


def reference(fdc_id):
    return NutritionReference(
        food=FoodCandidate(fdc_id=fdc_id, description="Synthetic food", data_type="Foundation"),
        calories_kcal=100, protein_g=None if fdc_id == 2 else 10,
        carbohydrate_g=20, fat_g=0, source_url="https://example.org/reference",
    )


class MealAnalyticsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = MealHistoryStore(Path(directory.name) / "test.sqlite3")
        self.app = FastAPI()
        self.app.include_router(history_router)
        self.app.include_router(analytics_router)
        self.app.dependency_overrides[get_history_store] = lambda: self.store
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        patcher = patch("app.services.nutrition_service.get_nutrition", side_effect=reference)
        self.lookup = patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, timestamp, fdc_id=1, grams=100):
        response = self.client.post(HISTORY, json={
            "items": [{"fdc_id": fdc_id, "grams": grams}],
            "consumed_at": timestamp, "save_to_history": True,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def summary(self, start="2026-12-01", end="2026-12-03"):
        response = self.client.get(URL, params={"start_date": start, "end_date": end})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_empty_dates_are_unknown_not_zero(self):
        data = self.summary()
        self.assertEqual(data["days_with_records"], 0)
        self.assertEqual(data["summary"]["meal_count"], 0)
        self.assertIsNone(data["summary"]["recorded_totals"]["calories_kcal"])
        self.assertEqual(len(data["days"]), 3)
        self.assertIsNone(data["days"][0]["recorded_totals"]["fat_g"])
        self.assertEqual(data["insights"][0]["code"], "empty_range")
        self.lookup.assert_not_called()

    def test_daily_and_range_totals_use_saved_snapshots(self):
        self.save("2026-12-01T12:00:00Z", grams=150)
        self.save("2026-12-01T18:00:00Z", grams=50)
        self.save("2026-12-03T12:00:00Z")
        self.lookup.reset_mock()
        data = self.summary()
        self.assertEqual(data["summary"]["meal_count"], 3)
        self.assertEqual(data["days_with_records"], 2)
        self.assertEqual(data["summary"]["recorded_totals"]["calories_kcal"], 300)
        self.assertEqual(data["days"][0]["recorded_totals"]["calories_kcal"], 200)
        self.assertEqual(data["days"][1]["meal_count"], 0)
        self.assertIsNone(data["days"][1]["recorded_totals"]["calories_kcal"])
        self.assertEqual(data["days"][2]["recorded_totals"]["fat_g"], 0)
        self.lookup.assert_not_called()

    def test_missing_values_propagate_and_counts_explain_why(self):
        self.save("2026-12-01T12:00:00Z")
        self.save("2026-12-02T12:00:00Z", fdc_id=2)
        data = self.summary()
        summary = data["summary"]
        self.assertEqual(summary["complete_meal_count"], 1)
        self.assertEqual(summary["known_meal_counts"]["protein_g"], 1)
        self.assertIsNone(summary["recorded_totals"]["protein_g"])
        self.assertEqual(summary["recorded_totals"]["fat_g"], 0)
        self.assertEqual(data["days"][0]["recorded_totals"]["protein_g"], 10)
        self.assertIn("missing_reference_values", [i["code"] for i in data["insights"]])

    def test_utc_boundaries_and_timezone_normalization(self):
        self.save("2026-11-30T19:00:00-05:00")
        self.save("2026-12-03T23:59:59.999999Z")
        self.save("2026-12-04T00:00:00Z")
        self.save("2026-11-30T23:59:59Z")
        data = self.summary()
        self.assertEqual(data["timezone"], "UTC")
        self.assertEqual(data["summary"]["meal_count"], 2)
        self.assertEqual([d["meal_count"] for d in data["days"]], [1, 0, 1])

    def test_update_and_delete_reflected_without_stale_cache(self):
        meal = self.save("2026-12-01T12:00:00Z")
        response = self.client.put(f"{HISTORY}/{meal['id']}", json={
            "items": [{"fdc_id": 1, "grams": 200}],
            "consumed_at": "2026-12-02T12:00:00Z", "save_to_history": True,
        })
        self.assertEqual(response.status_code, 200)
        data = self.summary()
        self.assertEqual(data["days"][0]["meal_count"], 0)
        self.assertEqual(data["days"][1]["recorded_totals"]["calories_kcal"], 200)
        self.assertEqual(self.client.delete(f"{HISTORY}/{meal['id']}").status_code, 204)
        self.assertEqual(self.summary()["summary"]["meal_count"], 0)

    def test_range_validation(self):
        for start, end in [
            ("2026-12-05", "2026-12-01"), ("2026-12-01", "2027-01-01"),
            ("bad", "2026-12-01"), ("9999-12-31", "9999-12-31"),
        ]:
            with self.subTest(start=start, end=end):
                response = self.client.get(URL, params={"start_date": start, "end_date": end})
                self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get(URL).status_code, 422)
        self.assertFalse(self.store.path.exists())

    def test_inclusive_one_and_thirty_one_day_ranges(self):
        self.assertEqual(len(self.summary("2026-12-01", "2026-12-01")["days"]), 1)
        self.assertEqual(len(self.summary("2026-12-01", "2026-12-31")["days"]), 31)

    def test_bounded_query_rejects_excess_without_partial_result(self):
        self.save("2026-12-01T12:00:00Z")
        self.save("2026-12-02T12:00:00Z")
        with patch("app.services.meal_history_service.MAX_ANALYTICS_MEALS", 1):
            response = self.client.get(URL, params={"start_date": "2026-12-01", "end_date": "2026-12-03"})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("summary", response.json())

    def test_disabled_history_includes_analytics(self):
        self.app.dependency_overrides.clear()
        with patch.dict(os.environ, {"NUTRIVISION_HISTORY_ENABLED": "false"}), patch("app.core.database.load_dotenv"):
            response = self.client.get(URL, params={"start_date": "2026-12-01", "end_date": "2026-12-03"})
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.store.path.exists())

    def test_storage_failure_sanitized(self):
        self.store.path = self.store.path.parent
        response = self.client.get(URL, params={"start_date": "2026-12-01", "end_date": "2026-12-03"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Local meal history is unavailable.")


if __name__ == "__main__":
    unittest.main()
