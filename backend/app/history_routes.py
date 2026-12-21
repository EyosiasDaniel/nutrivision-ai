"""Local-only, opt-in meal history API."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.core.database import DEFAULT_PATH, HistoryUnavailable, history_enabled
from app.schemas.meal_history import MealHistoryPage, SavedMeal, SaveMealRequest
from app.services.meal_history_service import MealHistoryStore, MealNotFound
from app.services.meal_nutrition_service import calculate_meal
from app.services.nutrition_service import NutritionError

router = APIRouter(prefix="/api/v1/history/meals", tags=["Meal history"])


def get_history_store() -> MealHistoryStore:
    if not history_enabled():
        raise HTTPException(503, "Local meal history is disabled.")
    return MealHistoryStore(DEFAULT_PATH)


def _history_error(exc: Exception) -> HTTPException:
    if isinstance(exc, MealNotFound):
        return HTTPException(404, "Meal not found.")
    if isinstance(exc, NutritionError):
        return HTTPException(exc.status_code, str(exc))
    return HTTPException(503, "Local meal history is unavailable.")


@router.post("", response_model=SavedMeal, status_code=201)
def save_meal(request: SaveMealRequest, store: MealHistoryStore = Depends(get_history_store)):
    try:
        return store.create(request, calculate_meal(request))
    except (HistoryUnavailable, NutritionError) as exc:
        raise _history_error(exc) from None


@router.get("", response_model=MealHistoryPage)
def list_meals(
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0, le=100000),
    store: MealHistoryStore = Depends(get_history_store),
):
    try:
        return store.list(limit, offset)
    except HistoryUnavailable as exc:
        raise _history_error(exc) from None


@router.get("/{meal_id}", response_model=SavedMeal)
def get_meal(meal_id: UUID, store: MealHistoryStore = Depends(get_history_store)):
    try:
        return store.get(meal_id)
    except (HistoryUnavailable, MealNotFound) as exc:
        raise _history_error(exc) from None


@router.put("/{meal_id}", response_model=SavedMeal)
def replace_meal(
    meal_id: UUID, request: SaveMealRequest, store: MealHistoryStore = Depends(get_history_store),
):
    try:
        store.get(meal_id)  # Avoid provider calls for nonexistent records.
        return store.update(meal_id, request, calculate_meal(request))
    except (HistoryUnavailable, MealNotFound, NutritionError) as exc:
        raise _history_error(exc) from None


@router.delete("/{meal_id}", status_code=204, response_class=Response)
def delete_meal(meal_id: UUID, store: MealHistoryStore = Depends(get_history_store)):
    try:
        store.delete(meal_id)
        return Response(status_code=204)
    except (HistoryUnavailable, MealNotFound) as exc:
        raise _history_error(exc) from None
