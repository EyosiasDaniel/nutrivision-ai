from typing import Literal
from pydantic import BaseModel, ConfigDict

class FoodObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    visible_ingredients: list[str]
    possible_ingredients: list[str]
    uncertainty: str

class MealObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["food_detected", "no_food_detected", "uncertain"]
    items: list[FoodObservation]
    limitations: list[str]

class MealVisionResponse(BaseModel):
    model: str
    observation: MealObservation
    warning: str
