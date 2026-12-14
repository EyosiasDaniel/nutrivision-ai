from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from app.services.image_processor import MAX_BYTES, ImageValidationError, ProcessedImage, preprocess_image

router = APIRouter(prefix="/api/v1/images", tags=["Images"])

class ImageMetadata(BaseModel):
    original_format: str
    original_width: int
    original_height: int
    width: int
    height: int
    output_format: str
    processed_bytes: int

async def read_processed_image(file: UploadFile) -> ProcessedImage:
    try:
        if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise HTTPException(415, "Only JPEG, PNG and WebP uploads are supported.")
        data = await file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "Image exceeds 5 MiB.")
        try:
            result = await run_in_threadpool(preprocess_image, data)
        except ImageValidationError as exc:
            raise HTTPException(422, str(exc)) from None
        expected = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
        if expected[result.original_format] != file.content_type:
            raise HTTPException(415, "Declared content type does not match decoded image.")
        return result
    finally:
        await file.close()


@router.post("/preprocess", response_model=ImageMetadata)
async def preprocess(file: UploadFile = File(...)):
    result = await read_processed_image(file)
    return ImageMetadata(original_format=result.original_format,
        original_width=result.original_width, original_height=result.original_height,
        width=result.width, height=result.height, output_format="JPEG",
        processed_bytes=len(result.jpeg))
