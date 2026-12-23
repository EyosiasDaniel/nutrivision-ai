"""Opt-in, read-only local analytics endpoint."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response

from app.core.database import HistoryUnavailable
from app.history_routes import get_history_store
from app.schemas.meal_analytics import MealAnalytics
from app.services.meal_analytics_service import summarize_meals, validate_range
from app.services.meal_history_service import MealHistoryStore

router = APIRouter(prefix="/api/v1/history", tags=["Meal analytics"])


@router.get("/analytics", response_model=MealAnalytics)
def analytics(
    start_date: date,
    end_date: date,
    response: Response,
    store: MealHistoryStore = Depends(get_history_store),
):
    response.headers["Cache-Control"] = "no-store"
    try:
        validate_range(start_date, end_date)
        meals = store.in_date_range(start_date, end_date)
        return summarize_meals(start_date, end_date, meals)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except HistoryUnavailable:
        raise HTTPException(503, "Local meal history is unavailable.") from None
