from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from app.image_routes import read_processed_image
from app.services.food_classifier import classify_food, ClassificationUnavailable

router = APIRouter(prefix="/api/v1/foods", tags=["Food recognition"])

class Prediction(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)

class ClassificationResponse(BaseModel):
    model: str
    predictions: list[Prediction]
    warning: str

@router.post("/classify", response_model=ClassificationResponse)
async def classify(file: UploadFile = File(...), top_k: int = Query(5, ge=1, le=5)):
    image = await read_processed_image(file)
    try:
        return await run_in_threadpool(classify_food, image.jpeg, top_k)
    except ClassificationUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
