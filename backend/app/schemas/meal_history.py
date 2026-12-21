"""Opt-in meal history input and output models."""
from datetime import datetime, timezone
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.schemas.meal_nutrition import MealNutritionRequest, MealNutritionResult


class SaveMealRequest(MealNutritionRequest):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    save_to_history: bool = Field(strict=True)
    label: str = Field(default="Meal", min_length=1, max_length=80)
    consumed_at: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("save_to_history")
    @classmethod
    def require_consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Explicit consent to save the meal locally is required.")
        return value

    @field_validator("consumed_at", mode="before")
    @classmethod
    def require_timestamp(cls, value):
        if not isinstance(value, (str, datetime)):
            raise ValueError("Use an ISO 8601 timestamp with a timezone offset.")
        return value

    @field_validator("consumed_at")
    @classmethod
    def normalize_time(cls, value: datetime) -> datetime:
        try:
            return value.astimezone(timezone.utc)
        except (OverflowError, ValueError):
            raise ValueError("Timestamp is outside the supported UTC range.") from None


class SavedMeal(BaseModel):
    id: UUID
    label: str
    consumed_at: AwareDatetime
    created_at: AwareDatetime
    updated_at: AwareDatetime
    nutrition: MealNutritionResult


class MealHistoryPage(BaseModel):
    meals: list[SavedMeal]
    limit: int
    offset: int
    has_more: bool
