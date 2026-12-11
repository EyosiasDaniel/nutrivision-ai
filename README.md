# NutriVision AI

AI-powered food recognition and estimated nutrition analysis platform. Project 2 of a 45-day AI engineering portfolio challenge.

## Current status

Day 13: FastAPI foundation, health endpoint, OpenAPI documentation and three initial automated tests. Food recognition, nutrient lookup, portion estimation and meal tracking are planned, not implemented.

## Local setup (Windows CMD)

```cmd
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r backend\requirements.txt
cd backend
python -m pytest -v
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs or GET /api/v1/health. No API key is required.

## Planned milestones

- Days 14–16: image validation, preprocessing, food classification and multimodal inference.
- Days 17–20: nutrition reference data, portion estimation, meal history and insights.
- Days 21–24: React dashboard, charts, testing and local Docker deployment.

See [architecture and safety boundaries](docs/architecture.md). Nutrition estimates are uncertain and are not medical advice. No raw food photos or personal meal records belong in this public repository.
