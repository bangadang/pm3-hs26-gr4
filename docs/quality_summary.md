# Project Status Summary

Snapshot of what is built and what is open on `main`. Details: [architecture/architecture.md](architecture/architecture.md), [components.md](components.md), [standards_review.md](standards_review.md).

## Where the project stands

The backend, the data, the delivery pipeline and the browser frontend (map and statistics page) are working and deployed.

| Area | State |
|------|-------|
| Pages | `/` (map), `/statistik` (statistics), `/health` |
| API | `/api/amenities`, `/api/amenities/types`, `/api/nearest`, `/api/stats?group_by=canton`, `/api/stats/` `by-amenity`, `by-canton`, `meta`, `completeness`, `tag-values`, `by-municipality`, `municipalities-without-water`, `data-quality`; validated parameters, JSON errors |
| Data | Snapshot of 45,147 points (15,292 main, 29,855 fallback), 26 cantons, 2,114 municipalities |
| Tests | 147 (unit and integration with a MongoDB testcontainer) |
| CI | GitHub Actions: `test` and `docker` jobs on every PR and on `main` |
| Delivery | `main` protected; merge -> CI -> Render deploy (`render.yaml`, `autoDeployTrigger: checksPass`) |
| Production | https://osm-drinking-water.onrender.com (Render free tier, Atlas M0) |
| Local setups | Dev (`docker compose up`), local demo (`docker compose -f docker-compose.yml up`), data seed (`--profile seed`) |
| Frontend | Clustered map of all drinking-water points, fallback places from zoom 12, popups, location, nearby list with filters, place search, phone layout; statistics page with KPIs, canton charts, completeness, value classes, municipalities and data quality. Checked in a headless browser, no automated frontend tests |

## What is built

### Backend
- Flask app factory, blueprints (`pages`, `amenities`, `nearest`, `stats`), service layer (`amenity_service`, `nearest_service`, `tag_values`), config classes, parameter validation, JSON error handlers, `/health`.
- `/api/nearest`: up to 10 points nearest first, automatic fallback to gastronomy and shops when no drinking-water point is in the radius, `category` and attribute `filter`s, never suggests points tagged as not drinkable or not public.
- Production refuses to start without `SECRET_KEY`.

### Data
- `backend/data_import/`: shared type list (`amenity_types.py`), resumable Overpass fetch (`fetch_osm.py`, one query per canton and type plus the boundaries), municipality assignment by point-in-polygon (`municipalities.py`), idempotent loader (`load_to_mongo.py`, upsert + prune; also fills the `municipalities` and `meta` collections).
- Main types: `drinking_water`, `water_point`. Fallbacks: `bar`, `pub`, `cafe`, `restaurant`, `supermarket`.
- Snapshot committed as `data/amenities.geojson.gz`; the runbook in [deployment/runbook.md](deployment/runbook.md) covers local seeding, the Atlas load and refreshes.

### Delivery
- One multi-stage Dockerfile for all setups; compose files for local use; `render.yaml` for production.
- Secrets only in the Render dashboard / local env files; Atlas allows Render's outbound ranges and developer IPs.

## Known issues
1. Large first load: all main points are fetched at start (paged, about 3.4 MB uncompressed); Flask does not compress responses.
2. No OpenAPI description, no coverage metric, no type checking in CI, no frontend tests (only template smoke tests).
3. Free-tier limits: Render sleeps when idle, Atlas M0 has no managed backups.

## Next steps
1. Clicking a bar in the canton chart opens the map for that canton (`/?canton=XX` already works).
2. Response compression or a slimmer point format for the first load.
3. Migration scaffolding and an Atlas backup routine.
4. API documentation, type checking and coverage in CI, a browser smoke test.

## How to use this repository
- **Run locally:** see the README (Running the app).
- **Deploy:** open a PR; after the merge Render deploys automatically.
- **Load or refresh data:** [deployment/runbook.md](deployment/runbook.md).
- **Add a feature:** [components.md](components.md) (quick reference) and the tests in `backend/tests/`.
