from fastapi import FastAPI

app = FastAPI(
    title="NutriVision AI",
    description="Food recognition and estimated nutrition analysis",
    version="0.1.0",
)

@app.get("/")
def root():
    return {"application": "NutriVision AI", "version": "0.1.0"}

@app.get("/api/v1/health")
def health():
    return {"status": "healthy", "service": "nutrivision-backend"}
