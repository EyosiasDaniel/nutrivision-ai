# NutriVision AI

AI-powered food recognition and estimated nutrition analysis platform. Project 2 of a 45-day AI engineering portfolio challenge.

## Current status

Day 17: image preprocessing, local and external recognition, and USDA nutrition reference lookup. Portion estimation and meal tracking are planned, not implemented.

## Local setup (Windows CMD)

```cmd
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r backend\requirements.txt
cd backend
python -m pytest -v
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs or GET /api/v1/health. No API key is required for local endpoints; external meal analysis requires one.

## Planned milestones

- Days 14–16: image validation, preprocessing, food classification and multimodal inference.
- Days 17–20: nutrition reference data, portion estimation, meal history and insights.
- Days 21–24: React dashboard, charts, testing and local Docker deployment.

See [architecture and safety boundaries](docs/architecture.md). Nutrition estimates are uncertain and are not medical advice. No raw food photos or personal meal records belong in this public repository.

## Image preprocessing (Day 14)

POST /api/v1/images/preprocess with multipart field `file`. Supported decoded formats: JPEG, PNG, WebP; declared MIME must match. Maximum 5 MiB and 16 million decoded pixels; animated images rejected. EXIF orientation is applied, transparency composited onto white, aspect ratio preserved, longest edge capped at 512 pixels without upscaling. A new RGB JPEG is encoded without original metadata. The endpoint returns dimensions, format and processed byte count, not the image itself. No external model calls or intentional persistent image storage.

Errors: 415 unsupported or mismatched MIME, 413 oversized file, 422 invalid image or missing upload. Multipart parsing can spool temporary files before the endpoint runs; production deployments need request-body limits and concurrency controls at the ingress. Metadata removal does not anonymize visible image content.

Use Swagger /docs to upload a synthetic or licensed food image. Run `python -m pytest -v` from backend after installing updated requirements. Food recognition is available through the separate classification endpoint below.

## Food recognition (Day 15)

POST /api/v1/foods/classify?top_k=5 with multipart field file. The same image validation pipeline runs before inference. The classifier uses nateraw/food (Food-101), Transformers and PyTorch on CPU, with lazy model loading, in-process caching and serialized inference. The first request requires internet access to download model weights; subsequent requests reuse the local cache. Only safetensors weights are accepted, and remote custom code is disabled. If compatible weights or dependencies are unavailable, the endpoint returns 503. Model availability and actual inference must be verified locally.

For a CPU-only Windows environment, install compatible torch and torchvision wheels first using `python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`, then install backend requirements.

Scores range from 0 to 1 and are softmax scores across the model's fixed food classes, not calibrated correctness probabilities. This is single-image classification, not detection of multiple ingredients or reliable rejection of non-food images. It cannot infer portion weight, calories or allergens. Confirm predictions manually. No image is sent to an external inference service. Model downloads are separate from image processing.

Run pytest from backend; classification route tests mock inference and require no model download. Test real inference separately in Swagger with a licensed food photograph. Model revision pinning, license review and production resource controls remain pending.

## Multimodal meal analysis (Day 16)

POST /api/v1/foods/analyze with multipart file and consent_to_external_processing=true. Consent defaults to false; only the literal string true is accepted. The validated, resized, metadata-stripped JPEG is sent to OpenAI for structured observations of distinct foods, visible ingredients, possible ingredients and uncertainty. No filename or original metadata is sent. Visible content may still contain personal information. No intentional local image persistence; provider data handling remains subject to provider policies. Requests set store=false, which is not a guarantee of zero retention.

Copy .env.example to .env in the repository root, set OPENAI_API_KEY and optionally OPENAI_VISION_MODEL (default gpt-4o-mini). Never commit secrets. External inference incurs separate API charges. Local classification remains available without an API key. Errors: 422 missing consent or invalid input, 503 missing configuration or provider rate limit, 504 timeout, 502 failed or inconsistent provider output. No automatic retries.

Observations are not verified ingredients, allergen checks, weights or nutrient measurements. Confirm foods manually before nutrition lookup. Tests mock external inference and do not incur charges. Real model compatibility and live inference require separate verification. Public deployment requires authentication, rate limits, spending controls and privacy review.

## Nutrition reference lookup (Day 17)

Obtain a USDA FoodData Central API key at https://fdc.nal.usda.gov/api-key-signup and add USDA_API_KEY to the root .env (do not overwrite existing credentials). No new Python dependencies are needed.

- GET /api/v1/nutrition/search?q=rice&limit=10 returns candidate descriptions and FDC IDs.
- GET /api/v1/nutrition/foods/{fdc_id} returns source-linked energy and macronutrients per 100 grams.

Search uses USDA ranking; users must select the correct food and preparation. Only Foundation, SR Legacy and Survey (FNDDS) generic food records are supported; branded records are excluded. Nutrients are selected by USDA nutrient IDs and units; missing or invalid values are null, not zero. Energy prefers nutrient 1008 then 2048 and 2047 in kcal. No automatic portion inference or AI-generated nutrition values. Reference values vary with preparation and composition.

Successful normalized responses are cached in memory for 15 minutes, up to 128 entries per process. Search terms and FDC IDs are sent to USDA, not photos. Avoid entering personal information in search. Provider errors map to 404, 502, 503 or 504. Tests use mocked responses; live USDA integration remains to be verified. Public deployment needs authentication and rate limits.
