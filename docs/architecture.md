# Architecture

Planned modular monolith: React/TypeScript client → FastAPI → image validation and preprocessing → food recognition → nutrition lookup → portion estimation → opt-in meal history.

Day 18 implements the API foundation, image preprocessing, local and optional external recognition, USDA reference lookup and deterministic portion-based nutrition calculations. Persistence and the frontend remain planned.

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
