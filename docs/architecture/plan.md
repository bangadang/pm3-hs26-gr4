# Implementation plan

## Run it locally

1. Install [uv](https://docs.astral.sh/uv/) and Docker; copy `.env.example` to `.env` if you want to change defaults.
2. Start the stack: `docker compose up` (dev, hot reload) and load the committed snapshot with `docker compose --profile seed run --rm seed`.
3. Open http://127.0.0.1:5000. Without Docker: start a local MongoDB, run `uv sync --project backend/app`, `uv run --project backend/app python -m backend.data_import.load_to_mongo`, then `FLASK_ENV=development PYTHONPATH=backend uv run --project backend/app flask --app app:create_app run --debug`.
4. Run the tests: `uv run --project backend/app pytest -q` (Docker is needed for the integration tests).

## Done
- Backend API with validation, JSON errors and `/health`; 59 tests; CI.
- Data: snapshot of 45,035 Swiss amenities (main and fallback types) with canton, loader for local MongoDB and Atlas.
- Deployment: Render + Atlas, auto deploy from protected `main` after CI.

## Roadmap
1. **Fix the frontend** against the current API (use the `FeatureCollection`, `/api/stats/by-canton`, error messages) and show main and fallback points differently.
2. **Nearest point:** `GET /api/nearest?lat&lon&radius`: nearest `main` point within the radius; if none, the nearest `fallback` points; return distance and a straight-line route (street routing can be added later). Uses `$nearSphere` on the existing 2dsphere index.
3. **Map performance:** load by viewport with `bbox` or cluster markers (15,217 main points, API limit 5,000).
4. **Data operations:** migration scaffolding based on `schema_version`, Atlas backup routine (`mongodump`), periodic snapshot refresh.
5. **Quality:** API documentation (OpenAPI), type checking in CI, coverage measurement, frontend smoke test.
6. **More amenity types** (for example toilets) through `backend/data_import/amenity_types.py` and a snapshot refresh.
