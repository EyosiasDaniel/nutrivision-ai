from fastapi import APIRouter, HTTPException, Path, Query
from app.schemas.meal_nutrition import MealNutritionRequest, MealNutritionResult
from app.services.meal_nutrition_service import calculate_meal
from app.schemas.nutrition import FoodSearch, NutritionReference
from app.services.nutrition_service import search_food, get_nutrition, NutritionError

router = APIRouter(prefix="/api/v1/nutrition", tags=["Nutrition"])

@router.get("/search", response_model=FoodSearch)
def search(q: str = Query(..., min_length=1, max_length=100),
           limit: int = Query(10, ge=1, le=20)):
    try:
        return search_food(q, limit)
    except NutritionError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None

@router.get("/foods/{fdc_id}", response_model=NutritionReference)
def reference(fdc_id: int = Path(..., gt=0, le=2147483647)):
    try:
        return get_nutrition(fdc_id)
    except NutritionError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None

@router.post("/meal", response_model=MealNutritionResult)
def meal_nutrition(request: MealNutritionRequest):
    """Estimate a meal from manually selected food IDs and measured gram amounts."""
    try:
        return calculate_meal(request)
    except NutritionError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None
