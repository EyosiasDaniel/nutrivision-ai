from fastapi import FastAPI
from app.image_routes import router as image_router
from app.classification_routes import router as classification_router
from app.vision_routes import router as vision_router
from app.nutrition_routes import router as nutrition_router
from app.history_routes import router as history_router
from app.analytics_routes import router as analytics_router

app = FastAPI(
    title="NutriVision AI",
    description="Food recognition and estimated nutrition analysis",
    version="0.1.0",
)

app.include_router(image_router)
app.include_router(classification_router)
app.include_router(vision_router)
app.include_router(nutrition_router)
app.include_router(history_router)
app.include_router(analytics_router)

@app.get("/")
def root():
    return {"application": "NutriVision AI", "version": "0.1.0"}

@app.get("/api/v1/health")
def health():
    return {"status": "healthy", "service": "nutrivision-backend"}
