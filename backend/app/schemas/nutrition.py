from pydantic import BaseModel, Field

class FoodCandidate(BaseModel):
    fdc_id: int = Field(gt=0)
    description: str
    data_type: str
    brand: str | None = None

class FoodSearch(BaseModel):
    query: str
    candidates: list[FoodCandidate]
    source: str = "USDA FoodData Central"

class NutritionReference(BaseModel):
    food: FoodCandidate
    basis_grams: int = 100
    calories_kcal: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    carbohydrate_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    source: str = "USDA FoodData Central"
    source_url: str
