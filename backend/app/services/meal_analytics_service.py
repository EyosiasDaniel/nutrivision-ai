"""Aggregate historical snapshots locally without external model or USDA calls."""
from datetime import date, timedelta, timezone
import math

from app.core.database import HistoryUnavailable
from app.schemas.meal_analytics import DailySummary, DataInsight, LoggedSummary, MealAnalytics
from app.schemas.meal_history import SavedMeal
from app.services.meal_nutrition_service import NUTRIENT_FIELDS

MAX_DAYS = 31


def validate_range(start: date, end: date) -> None:
    if start > end or (end - start).days >= MAX_DAYS or end == date.max:
        raise ValueError("Choose an inclusive UTC date range of one to 31 days.")


def _summary(meals: list[SavedMeal]) -> LoggedSummary:
    counts = {}
    totals = {}
    for name in NUTRIENT_FIELDS:
        known = [
            value for meal in meals
            if (value := getattr(meal.nutrition.totals, name)) is not None
        ]
        counts[name] = len(known)
        # Do not imply partial records represent a complete total.
        totals[name] = None
        if meals and len(known) == len(meals):
            try:
                total = math.fsum(known)
            except OverflowError:
                raise HistoryUnavailable("Saved nutrient totals exceed the supported range.") from None
            if not math.isfinite(total):
                raise HistoryUnavailable("Saved nutrient totals exceed the supported range.")
            totals[name] = round(total, 2)
    return LoggedSummary(
        meal_count=len(meals),
        complete_meal_count=sum(
            all(getattr(meal.nutrition.totals, name) is not None for name in NUTRIENT_FIELDS)
            for meal in meals
        ),
        known_meal_counts=counts,
        recorded_totals=totals,
    )


def summarize_meals(start: date, end: date, meals: list[SavedMeal]) -> MealAnalytics:
    validate_range(start, end)
    buckets = {
        start + timedelta(days=i): []
        for i in range((end - start).days + 1)
    }
    for meal in meals:
        # Storage normalizes timestamps to UTC.
        day = meal.consumed_at.astimezone(timezone.utc).date()
        if day not in buckets:
            raise HistoryUnavailable("Saved meal date does not match the requested range.")
        buckets[day].append(meal)

    days = [
        DailySummary(date=day, **_summary(entries).model_dump())
        for day, entries in buckets.items()
    ]
    total = _summary(meals)
    active = sum(bool(day.meal_count) for day in days)
    insights = []
    if not meals:
        insights.append(DataInsight(code="empty_range", message="No saved meals in this date range."))
    if active < len(days):
        insights.append(DataInsight(
            code="unlogged_days",
            message=f"{len(days) - active} date(s) have no saved meals; intake on those dates is unknown.",
        ))
    incomplete = total.meal_count - total.complete_meal_count
    if incomplete:
        insights.append(DataInsight(
            code="missing_reference_values",
            message=f"{incomplete} saved meal(s) have missing nutrient reference values.",
        ))
    insights.append(DataInsight(
        code="recorded_data_only",
        message="These results reflect saved records only and do not assess nutritional adequacy.",
    ))
    return MealAnalytics(
        start_date=start, end_date=end, days_with_records=active,
        summary=total, days=days, insights=insights,
    )
