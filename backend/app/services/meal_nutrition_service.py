"""Scale source nutrition data by user-entered quantities, never by image guesses."""
import math

from app.schemas.meal_nutrition import (
    MealNutritionRequest,
    MealNutritionResult,
    Nutrients,
    PortionEstimate,
)
from app.schemas.nutrition import NutritionReference
from app.services import nutrition_service

NUTRIENT_FIELDS = ("calories_kcal", "protein_g", "carbohydrate_g", "fat_g")


def _scale(reference: NutritionReference, grams: float) -> dict[str, float | None]:
    if reference.basis_grams != 100:
        raise nutrition_service.NutritionError(502, "Unexpected nutrition reference basis.")
    values = {}
    for name in NUTRIENT_FIELDS:
        value = getattr(reference, name)
        scaled = None if value is None else value * (grams / 100)
        if scaled is not None and (not math.isfinite(scaled) or scaled < 0):
            raise nutrition_service.NutritionError(502, "Invalid scaled nutrient value.")
        values[name] = scaled
    return values


def _rounded(values: dict[str, float | None]) -> Nutrients:
    return Nutrients(**{
        name: None if value is None else round(value, 2)
        for name, value in values.items()
    })


def calculate_meal(request: MealNutritionRequest) -> MealNutritionResult:
    """Resolve distinct food IDs once; total unrounded values before display rounding."""
    references = {}
    portions = []
    raw_portions = []

    for item in request.items:
        if item.fdc_id not in references:
            reference = nutrition_service.get_nutrition(item.fdc_id)
            if reference.food.fdc_id != item.fdc_id:
                raise nutrition_service.NutritionError(502, "Unexpected nutrition reference ID.")
            references[item.fdc_id] = reference

        reference = references[item.fdc_id]
        values = _scale(reference, item.grams)
        raw_portions.append(values)
        portions.append(PortionEstimate(
            grams=item.grams,
            reference=reference,
            estimated_nutrients=_rounded(values),
            missing_nutrients=[name for name in NUTRIENT_FIELDS if values[name] is None],
        ))

    totals = {}
    for name in NUTRIENT_FIELDS:
        values = [portion[name] for portion in raw_portions]
        if any(value is None for value in values):
            totals[name] = None
        else:
            try:
                totals[name] = math.fsum(values)
            except OverflowError:
                raise nutrition_service.NutritionError(502, "Invalid nutrient total.") from None
            if not math.isfinite(totals[name]):
                raise nutrition_service.NutritionError(502, "Invalid nutrient total.")

    missing = [name for name in NUTRIENT_FIELDS if totals[name] is None]
    return MealNutritionResult(
        portions=portions,
        total_grams=math.fsum(item.grams for item in request.items),
        totals=_rounded(totals),
        missing_nutrients=missing,
        is_complete=not missing,
    )
