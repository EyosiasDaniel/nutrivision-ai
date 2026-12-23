"""Read-only summaries of logged meal snapshots; not dietary assessments."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.meal_nutrition import Nutrients


class NutrientRecordCounts(BaseModel):
    calories_kcal: int = Field(ge=0)
    protein_g: int = Field(ge=0)
    carbohydrate_g: int = Field(ge=0)
    fat_g: int = Field(ge=0)


class LoggedSummary(BaseModel):
    meal_count: int = Field(ge=0)
    complete_meal_count: int = Field(ge=0)
    known_meal_counts: NutrientRecordCounts
    recorded_totals: Nutrients


class DailySummary(LoggedSummary):
    date: date


class DataInsight(BaseModel):
    code: Literal["empty_range", "unlogged_days", "missing_reference_values", "recorded_data_only"]
    message: str


class MealAnalytics(BaseModel):
    start_date: date
    end_date: date
    timezone: Literal["UTC"] = "UTC"
    days_with_records: int
    summary: LoggedSummary
    days: list[DailySummary]
    insights: list[DataInsight]
    insight_method: Literal["deterministic_data_quality_rules"] = "deterministic_data_quality_rules"
    disclaimer: str = (
        "Summaries describe saved meal snapshots only, not complete food intake or health. "
        "Missing values and unlogged dates are unknown, not zero. "
        "No dietary targets or medical recommendations are provided."
    )
