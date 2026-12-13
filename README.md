# NutriVision AI

AI-powered food recognition and estimated nutrition analysis platform. Project 2 of a 45-day AI engineering portfolio challenge.

## Current status

Day 14: FastAPI foundation and image preprocessing endpoint with validation, resizing and metadata removal. Food recognition, nutrient lookup, portion estimation and meal tracking are planned, not implemented.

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

## Image preprocessing (Day 14)

POST /api/v1/images/preprocess with multipart field `file`. Supported decoded formats: JPEG, PNG, WebP; declared MIME must match. Maximum 5 MiB and 16 million decoded pixels; animated images rejected. EXIF orientation is applied, transparency composited onto white, aspect ratio preserved, longest edge capped at 512 pixels without upscaling. A new RGB JPEG is encoded without original metadata. The endpoint returns dimensions, format and processed byte count, not the image itself. No external model calls or intentional persistent image storage.

Errors: 415 unsupported or mismatched MIME, 413 oversized file, 422 invalid image or missing upload. Multipart parsing can spool temporary files before the endpoint runs; production deployments need request-body limits and concurrency controls at the ingress. Metadata removal does not anonymize visible image content.

Use Swagger /docs to upload a synthetic or licensed food image. Run `python -m pytest -v` from backend after installing updated requirements. Food recognition is not implemented yet.
