# Project Status Summary

Snapshot of what is built and what is open on `main`. Details: [architecture/architecture.md](architecture/architecture.md), [components.md](components.md), [standards_review.md](standards_review.md).

## Where the project stands

The backend, the data, the delivery pipeline and a simple browser frontend are working and deployed.

| Area | State |
|------|-------|
| API (`/api/amenities`, `/api/amenities/types`, `/api/stats/by-amenity`, `/api/stats/by-canton`, `/health`) | Working, validated, JSON errors |
| Data | 45,035 documents in MongoDB Atlas (15,217 main, 29,818 fallback), 26 cantons |
| Tests | 60 (unit and integration with a MongoDB testcontainer) |
| CI | GitHub Actions: `test` and `docker` jobs on every PR and on `main` |
| Delivery | `main` protected; merge -> CI -> Render deploy (`render.yaml`, `autoDeployTrigger: checksPass`) |
| Production | https://osm-drinking-water.onrender.com (Render free tier, Atlas M0) |
| Local setups | Dev (`docker compose up`), local demo (`docker compose -f docker-compose.yml up`), data seed (`--profile seed`) |
| Frontend | Simple but working: map of the visible area, type dropdown, canton chart (checked in a headless browser) |

## What is built

### Backend
- Flask app factory, blueprints (`pages`, `amenities`, `stats`), service layer, config classes, parameter validation, JSON error handlers, `/health`.
- Production refuses to start without `SECRET_KEY`.

### Data
- `backend/data_import/`: shared type list (`amenity_types.py`), resumable Overpass fetch (`fetch_osm.py`, one query per canton and type), idempotent loader (`load_to_mongo.py`, upsert + prune).
- Main types: `drinking_water`, `water_point`. Fallbacks: `bar`, `pub`, `cafe`, `restaurant`, `supermarket`.
- Snapshot committed as `data/amenities.geojson.gz`; the runbook in [deployment/runbook.md](deployment/runbook.md) covers local seeding, the Atlas load and refreshes.

### Delivery
- One multi-stage Dockerfile for all setups; compose files for local use; `render.yaml` for production.
- Secrets only in the Render dashboard / local env files; Atlas allows Render's outbound ranges and developer IPs.

## Known issues
1. The map shows at most 5,000 points per view (API maximum) of 15,217 main points; zoomed out the status line asks to zoom in. Clustering would remove the limit.
2. No OpenAPI description, no coverage metric, no frontend tests (only a template smoke test).
3. Free-tier limits: Render sleeps when idle, Atlas M0 has no managed backups.

## Next steps
1. `/api/nearest` with fallbacks and a straight-line route, and a UI for it.
2. Marker clustering for the map.
3. Migration scaffolding and Atlas backup routine.
4. API documentation and type checking in CI.

## How to use this repository
- **Run locally:** see the README (Running the app).
- **Deploy:** open a PR; after the merge Render deploys automatically.
- **Load or refresh data:** [deployment/runbook.md](deployment/runbook.md).
- **Add a feature:** [components.md](components.md) (quick reference) and the tests in `backend/tests/`.
