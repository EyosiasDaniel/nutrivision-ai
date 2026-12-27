# Architecture

Planned modular monolith: React/TypeScript client → FastAPI → image validation and preprocessing → food recognition → nutrition lookup → portion estimation → opt-in meal history.

Day 21 connects the existing image recognition, USDA lookup, portion calculation, opt-in SQLite history and read-only analytics services to a React/TypeScript dashboard.

## Data and safety boundaries

- Validate image format, byte size and decoded dimensions before inference.
- Avoid persisting raw images by default; remove unnecessary metadata before external processing.
- Obtain explicit consent before sending images to an external model.
- Treat recognized foods and portions as uncertain; let users correct them.
- Calculate nutrient estimates from documented reference data and user-confirmed quantities. Do not invent exact nutrient values from photographs.
- Do not claim medical advice, allergy safety or suitability for clinical diets.
- Use synthetic or appropriately licensed images in public tests.

## Meal nutrition flow

User-confirmed food IDs and gram amounts → request validation → USDA reference resolution (one lookup per distinct ID) → per-portion nutrient scaling → totals and explicit missing-value reporting. Source references are retained in the response for traceability. Totals are unknown for any nutrient missing from a portion. No user meals are persisted by this endpoint; the existing cache holds reference data only.

## Local persistence

The calculation endpoint remains stateless. The separate history router requires both local feature enablement and explicit save consent on write requests. A service calculates the nutrition snapshot before a parameterized SQLite insert or update; reads use persisted snapshots without external calls. The meals table stores UUID, label, UTC consumption/creation/update timestamps and the validated nutrition JSON. An index supports descending consumption-time pagination.

SQLite connections are short-lived, transactions commit or roll back automatically, and missing values remain null in stored snapshots. No photos or keys are persisted. This is a single-user, local-only prototype with no authentication or encryption; do not expose its history endpoints publicly. Future deployment requires per-user access controls and a retention/privacy policy.

## Local analytics

An indexed, bounded UTC time-range query selects saved meal snapshots. The analytics service groups records into dates, computes nullable recorded nutrient totals and counts how many meals contain each reference value. Empty dates and incomplete values remain unknown. Data-quality insights use deterministic rules; no external calls or dietary recommendations. The history feature flag also protects the analytics endpoint. Live records are read from SQLite on each request, and no analytics results are persisted.

## Frontend

A React client uses typed request/response contracts, pure input validation and a same-origin Vite development/preview proxy to the loopback FastAPI server. User selections remain in component memory; the image preview uses a revocable object URL. Separate consent gates control external image analysis and local meal storage. Unknown nutrients remain unknown. History is loaded only on request, and the dashboard invalidates history/analytics after mutations. No browser-side API keys or persistent browser storage. This is a local-only prototype, not an authenticated public service.
