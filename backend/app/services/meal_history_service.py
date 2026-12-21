"""CRUD operations for server-calculated nutrition snapshots."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import ValidationError

from app.core.database import connect, HistoryUnavailable
from app.schemas.meal_history import MealHistoryPage, SavedMeal, SaveMealRequest
from app.schemas.meal_nutrition import MealNutritionResult


class MealNotFound(LookupError):
    pass


def _utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _record(row) -> SavedMeal:
    if row is None:
        raise MealNotFound("Meal not found.")
    try:
        return SavedMeal(
            id=row["id"],
            label=row["label"],
            consumed_at=row["consumed_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            nutrition=MealNutritionResult.model_validate_json(row["nutrition_json"]),
        )
    except ValidationError:
        raise HistoryUnavailable("Saved meal data is invalid.") from None


class MealHistoryStore:
    def __init__(self, path: Path):
        self.path = path

    def create(self, request: SaveMealRequest, nutrition: MealNutritionResult) -> SavedMeal:
        meal_id = str(uuid4())
        now = _utc(datetime.now(timezone.utc))
        with connect(self.path) as db:
            db.execute(
                "INSERT INTO meals VALUES (?, ?, ?, ?, ?, ?)",
                (meal_id, request.label, _utc(request.consumed_at), now, now,
                 nutrition.model_dump_json()),
            )
            return _record(db.execute("SELECT * FROM meals WHERE id = ?", (meal_id,)).fetchone())

    def get(self, meal_id: UUID) -> SavedMeal:
        with connect(self.path) as db:
            return _record(db.execute("SELECT * FROM meals WHERE id = ?", (str(meal_id),)).fetchone())

    def list(self, limit: int, offset: int) -> MealHistoryPage:
        with connect(self.path) as db:
            rows = db.execute(
                "SELECT * FROM meals ORDER BY consumed_at DESC, id DESC LIMIT ? OFFSET ?",
                (limit + 1, offset),
            ).fetchall()
            return MealHistoryPage(
                meals=[_record(row) for row in rows[:limit]],
                limit=limit, offset=offset, has_more=len(rows) > limit,
            )

    def update(self, meal_id: UUID, request: SaveMealRequest, nutrition: MealNutritionResult) -> SavedMeal:
        with connect(self.path) as db:
            changed = db.execute(
                "UPDATE meals SET label = ?, consumed_at = ?, updated_at = ?, nutrition_json = ? WHERE id = ?",
                (request.label, _utc(request.consumed_at), _utc(datetime.now(timezone.utc)),
                 nutrition.model_dump_json(), str(meal_id)),
            )
            if changed.rowcount == 0:
                raise MealNotFound("Meal not found.")
            return _record(db.execute("SELECT * FROM meals WHERE id = ?", (str(meal_id),)).fetchone())

    def delete(self, meal_id: UUID) -> None:
        with connect(self.path) as db:
            changed = db.execute("DELETE FROM meals WHERE id = ?", (str(meal_id),))
            if changed.rowcount == 0:
                raise MealNotFound("Meal not found.")
