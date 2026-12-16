from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from app.image_routes import read_processed_image
from app.schemas.meal_vision import MealVisionResponse
from app.services.meal_vision import analyze_meal, VisionError

router = APIRouter(prefix="/api/v1/foods", tags=["Meal vision"])

@router.post("/analyze", response_model=MealVisionResponse)
async def analyze(file: UploadFile = File(...),
                  consent_to_external_processing: str = Form("false")):
    if consent_to_external_processing != "true":
        await file.close()
        raise HTTPException(422, "Explicit consent to external image processing is required.")
    image = await read_processed_image(file)
    try:
        return await run_in_threadpool(analyze_meal, image.jpeg)
    except VisionError as exc:
        raise HTTPException(exc.status_code, str(exc)) from None
