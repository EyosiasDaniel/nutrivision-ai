# NutriVision AI

AI-powered food recognition and estimated nutrition analysis platform. Project 2 of a 45-day AI engineering portfolio challenge.

## Current status

Day 21: image preprocessing, food recognition, USDA lookup, portion calculations, opt-in SQLite history, historical analytics and a React dashboard. Interactive charts and deployment remain planned.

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

## Portion-based meal calculation (Day 18)

POST /api/v1/nutrition/meal accepts one to ten manually selected foods with user-entered weights in grams. Use the nutrition search endpoint to select an FDC ID matching the actual preparation, then enter the measured quantity.

Example request (replace the illustrative FDC IDs with IDs returned by search):

```json
{
  "items": [
    {"fdc_id": 123, "grams": 150},
    {"fdc_id": 456, "grams": 75}
  ]
}
```

The service resolves each distinct ID once through the existing USDA lookup and scales each reference nutrient by grams / 100. Repeated IDs count as separate portions. The response includes each portion's original reference, source URL, estimated nutrients, combined mass, meal totals and missing nutrient names. Displayed nutrient values are rounded to two decimal places after calculations; totals use unrounded amounts and can differ slightly from sums of displayed portions. A missing nutrient in any portion makes that nutrient's meal total null; a true zero remains zero.

Weights must be positive finite numbers at most 10,000 grams per item; this and the ten-item limit are API resource/validation bounds, not serving recommendations. No automatic weight inference, dietary targets, or meal storage. Only food IDs, not weights or photos, are needed by USDA. Invalid requests return 422; provider failures return their existing status without a partial meal result. A USDA key is required for live lookup, but the automated tests use synthetic data and mock the provider. No new dependencies.

From backend, run `python -m unittest discover -s tests -p test_meal_nutrition.py -v` for focused offline tests or `python -m pytest -v` for the entire suite. To manually verify, search for foods in Swagger and submit their IDs and gram amounts to the meal endpoint.

## Local meal history (Day 19)

History is disabled by default. To use it on your own computer, set `NUTRIVISION_HISTORY_ENABLED=true` in the root .env (keep your existing keys). Restart the API and use the local loopback address, 127.0.0.1. **Do not enable this single-user prototype on a public or shared server:** it is not authenticated or isolated per user.

- POST /api/v1/history/meals — save a new meal (201).
- GET /api/v1/history/meals?limit=20&offset=0 — list saved meals, most recent consumed time first, with pagination and has_more.
- GET /api/v1/history/meals/{meal_id} — retrieve a saved snapshot.
- PUT /api/v1/history/meals/{meal_id} — replace a meal and recalculate nutrition from USDA references.
- DELETE /api/v1/history/meals/{meal_id} — remove a meal (204, no response body).

Example save/replace request (use an actual FDC ID from search; timestamp is optional and defaults to the current time):

```json
{
  "items": [{"fdc_id": 123, "grams": 150}],
  "label": "Lunch",
  "consumed_at": "2026-12-20T12:00:00-05:00",
  "save_to_history": true
}
```

The request must explicitly opt in to storage. Timestamps must include an offset and are normalized to UTC. A UUID identifies each meal; creation and update timestamps are generated by the server. Create and replace recalculate nutrition server-side and require USDA lookup access; reads and deletes do not contact USDA. If a nutrition lookup fails, the existing history is unchanged. Missing values remain null in stored snapshots.

SQLite is included with Python. The database is created lazily at .data/meal_history.sqlite3 in the repository root and ignored by Git, along with sidecar files. Saved records contain meal labels, timestamps, portion weights and source-linked nutrition estimates, not raw images or API keys. These records are sensitive local data; the database is not encrypted by this application. Delete removes the record from the active database (not backups or a guarantee of forensic erasure). Disabling history prevents access but does not delete existing records.

Unknown UUIDs return 404; invalid inputs return 422; disabled or unavailable storage returns 503. Existing nutrition provider error statuses are preserved. For focused offline tests run `python -m unittest discover -s tests -p test_meal_history.py -v` from backend. Tests use temporary SQLite files and mock USDA. No new dependencies.

## Historical meal analytics (Day 20)

GET /api/v1/history/analytics?start_date=2026-12-01&end_date=2026-12-07

History must be enabled locally as described above. The inclusive range is one to 31 UTC dates; timestamps are grouped by UTC, not the device's local timezone. The endpoint returns one entry per date, a range-level summary, recorded meal counts, nutrient data completeness counts and deterministic data-quality messages. It uses saved nutrition snapshots only, so no USDA lookup, external LLM or API key is needed to read existing records. Responses use Cache-Control: no-store.

A nutrient total is null if there are no records or any included meal lacks that nutrient; known zero values stay zero. Unlogged days are not interpreted as zero intake. Range totals aggregate the stored meal estimates, which were previously rounded to two decimal places. Results describe saved records, not actual complete intake. Insights are local rules about missing data and record availability, not LLM output, nutritional adequacy assessments, dietary targets or recommendations.

For bounded reads, ranges containing more than 5,000 meals return 422 instead of silently truncating. Invalid date ranges return 422; disabled/unavailable history returns 503. Changes and deletions are reflected on the next request. Do not expose local history or analytics publicly.

Run `python -m unittest discover -s tests -p test_meal_analytics.py -v` from backend for offline tests using temporary SQLite storage and mocked USDA. No new Python dependencies.

## React dashboard (Day 21)

Start the backend on 127.0.0.1:8000. In a second CMD terminal, enter the frontend folder and run:

```cmd
npm ci
npm test
npm run build
npm run dev
```

Open http://127.0.0.1:5173. Node 22.18+ is required. The dashboard supports optional local or consented external image recognition, USDA food search, measured portion entry, estimates with provenance, opt-in saving and viewing/deleting history, and date-range analytics summaries. The same-origin Vite proxy sends /api calls to the local backend; secrets remain in the backend .env. No new backend dependencies. No dietary targets or advice. History and analytics must remain local-only.

See [frontend setup and smoke testing](frontend/README.md). Charts and Docker deployment are upcoming milestones.
