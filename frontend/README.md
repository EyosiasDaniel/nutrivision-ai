# NutriVision AI frontend

React 19 + TypeScript + Vite. Node.js 22.18 or newer is required for the development and built-in test commands.

## Local development

Start the FastAPI backend from `backend` with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. In a second terminal, from `frontend`:

```cmd
npm ci
npm test
npm run build
npm run dev
```

Open http://127.0.0.1:5173. The dev server proxies same-origin /api requests to the local backend. For a local production-bundle smoke test use `npm run preview` and http://127.0.0.1:4173 (backend still running). Do not bind the development or preview server to a public interface.

## Workflow

1. Select a JPEG, PNG or WebP photo and run local recognition, or skip the photo and search for food manually. Optional external analysis requires separate explicit consent.
2. Search USDA references; choose matching food and preparation. Reference search and calculation need the backend's USDA_API_KEY.
3. Enter measured quantities and calculate estimates. Unknown values display as Unknown, never zero.
4. With backend history enabled, explicitly opt in to saving a calculated meal. Load and page saved meals; inspect or delete them.
5. Choose a UTC date range for a read-only summary of saved records and data-quality insights.

No API credentials are stored in the frontend. Photos are previewed with ephemeral browser object URLs; data stays in component state, not browser storage. The optional external model sends the selected image to its provider through the backend. Meal history and analytics are local-only single-user features with no authentication or encryption. Do not deploy them publicly. Charts and richer history editing are planned separately.

`npm test` uses Node's built-in runner to test input validation, null handling, consent gates and mocked HTTP contracts without actual provider calls. The production build checks TypeScript and bundles React; manual browser testing with the live backend is separate. See the root README for backend configuration and tests.
