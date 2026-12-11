# Architecture

Planned modular monolith: React/TypeScript client → FastAPI → image validation and preprocessing → food recognition → nutrition lookup → portion estimation → opt-in meal history.

Day 13 implements only the API foundation. Subsequent stages will separate services, schemas and persistence as they are introduced.

## Data and safety boundaries

- Validate image format, byte size and decoded dimensions before inference.
- Avoid persisting raw images by default; remove unnecessary metadata before external processing.
- Obtain explicit consent before sending images to an external model.
- Treat recognized foods and portions as uncertain; let users correct them.
- Calculate nutrient estimates from documented reference data and user-confirmed quantities. Do not invent exact nutrient values from photographs.
- Do not claim medical advice, allergy safety or suitability for clinical diets.
- Use synthetic or appropriately licensed images in public tests.
