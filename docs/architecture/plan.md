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
- Simple frontend: map of the visible area, type dropdown (main and fallback types), canton chart.

## Roadmap
1. **Nearest point:** `GET /api/nearest` is implemented (nearest `main` points within the radius, else `fallback`, with distances, via `$geoNear`). Still open: a UI for it (list, location button) and a straight-line route (street routing can be added later).
2. **Map performance:** the map already loads by viewport; add marker clustering (15,217 main points, API limit 5,000 per request).
3. **Data operations:** migration scaffolding based on `schema_version`, Atlas backup routine (`mongodump`), periodic snapshot refresh.
4. **Quality:** API documentation (OpenAPI), type checking in CI, coverage measurement, browser smoke test in CI.
5. **More amenity types** (for example toilets) through `backend/data_import/amenity_types.py` and a snapshot refresh.
