# Implementation plan

## Run it locally

1. Install [uv](https://docs.astral.sh/uv/) and Docker; copy `.env.example` to `.env` if you want to change defaults.
2. Start the stack: `docker compose up` (dev, hot reload) and load the committed snapshot with `docker compose --profile seed run --rm seed`.
3. Open http://127.0.0.1:5000. Without Docker: start a local MongoDB, run `uv sync --project backend/app`, `uv run --project backend/app python -m backend.data_import.load_to_mongo`, then `FLASK_ENV=development PYTHONPATH=backend uv run --project backend/app flask --app app:create_app run --debug`.
4. Run the tests: `uv run --project backend/app pytest -q` (Docker is needed for the integration tests).

## Done
- Backend API with validation, JSON errors and `/health`; 60 tests; CI.
- Data: snapshot of 45,035 Swiss amenities (main and fallback types) with canton, loader for local MongoDB and Atlas.
- Deployment: Render + Atlas, auto deploy from protected `main` after CI.
- Frontend after the mockup: map of all drinking-water points, categories with legend, popups, automatic location, nearby list with distances and straight-line route, filters, place search, phone layout with tab bar and sheet. Statistics page with the canton chart.

## Roadmap
1. **Statistics page:** reference values per inhabitants and area, tag completeness, top towns, click on a bar opens the map for that canton (`/?canton=XX` already works).
2. **First load:** compress API responses or send a slimmer point format for the map.
3. **Data operations:** migration scaffolding based on `schema_version`, Atlas backup routine (`mongodump`), periodic snapshot refresh.
4. **Quality:** API documentation (OpenAPI), type checking in CI, coverage measurement, browser smoke test in CI.
5. **More amenity types** (for example toilets) through `backend/data_import/amenity_types.py` and a snapshot refresh.
