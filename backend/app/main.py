from fastapi import FastAPI
from app.image_routes import router as image_router
from app.classification_routes import router as classification_router

app = FastAPI(
    title="NutriVision AI",
    description="Food recognition and estimated nutrition analysis",
    version="0.1.0",
)

app.include_router(image_router)
app.include_router(classification_router)

@app.get("/")
def root():
    return {"application": "NutriVision AI", "version": "0.1.0"}

@app.get("/api/v1/health")
def health():
    return {"status": "healthy", "service": "nutrivision-backend"}
