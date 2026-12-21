"""Validated inputs and source-linked outputs for portion calculations."""
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.nutrition import NutritionReference


class MealItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fdc_id: int = Field(strict=True, gt=0, le=2147483647)
    grams: float = Field(strict=True, gt=0, le=10000, allow_inf_nan=False)


class MealNutritionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[MealItem] = Field(min_length=1, max_length=10)


class Nutrients(BaseModel):
    calories_kcal: float | None = Field(ge=0, allow_inf_nan=False)
    protein_g: float | None = Field(ge=0, allow_inf_nan=False)
    carbohydrate_g: float | None = Field(ge=0, allow_inf_nan=False)
    fat_g: float | None = Field(ge=0, allow_inf_nan=False)


class PortionEstimate(BaseModel):
    grams: float
    reference: NutritionReference
    estimated_nutrients: Nutrients
    missing_nutrients: list[str]


class MealNutritionResult(BaseModel):
    portions: list[PortionEstimate]
    total_grams: float
    totals: Nutrients
    missing_nutrients: list[str]
    is_complete: bool
    disclaimer: str = (
        "Estimates based on selected food references and user-entered weights; "
        "actual composition may vary. Not a dietary recommendation."
    )
