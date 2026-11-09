# Architecture

## Overview

OSM Drinking Water Finder is a Flask web application that serves OpenStreetMap points for Switzerland (drinking water, plus fallback places such as cafes and supermarkets) from MongoDB, with a Leaflet map and Chart.js statistics in the browser.

**Stack**
- **Backend:** Flask 3 (Python 3.12), PyMongo, gunicorn in containers
- **Frontend:** Jinja2 template + vanilla JavaScript (Leaflet 1.9.4, Chart.js 4.4.4, jQuery 3.7.1 from CDNs)
- **Database:** MongoDB (2dsphere geospatial index, aggregation pipelines); MongoDB Atlas (M0) in production
- **Data:** a committed GeoJSON snapshot built from Overpass queries (see [Data pipeline](#data-pipeline-backenddata_import))
- **Hosting and delivery:** Render (Docker web service), GitHub Actions CI, auto deploy from `main`

For the file-level breakdown see [../components.md](../components.md).

---

## Runtime architecture

```
 Browser
   │  HTTPS
   ▼
 Render web service (Docker, gunicorn on $PORT)
   ├─ routes: pages (/, /health), amenities (/api/amenities...), stats (/api/stats/...)
   ├─ validation (query parameters) and JSON error handlers
   └─ services: amenity_service (queries, aggregations, GeoJSON)
   │  PyMongo (TLS, mongodb+srv)
   ▼
 MongoDB Atlas  ─ database `osm`, collection `amenities`
   indexes: unique (type, osm_id), location 2dsphere, amenity, category, (canton, amenity)
```

Locally the same image talks to a `mongo` container started by Docker Compose.

## Delivery pipeline

```
 feature branch ──PR──▶ GitHub Actions CI ──▶ merge to main (protected)
                         ├─ test:   pytest (unit + testcontainers MongoDB)
                         └─ docker: compose config, dev + production image build,
                                    smoke test of the production image
                                           │ checks pass on main
                                           ▼
                        Render builds backend/Dockerfile (target runtime, context = repo root)
                                           │ waits for GET /health = 200
                                           ▼
                                      live service
```

- `main` is protected: a pull request is required and the `test` and `docker` checks must pass.
- `render.yaml` sets `autoDeployTrigger: checksPass`, so a commit that fails CI is never deployed.
- `/health` pings MongoDB, so a deploy with a broken database connection does not go live.
- Atlas allows Render's outbound ranges for the Frankfurt region and the developers' own IPs (Network Access / IP Access List).
- Rollback: redeploy an earlier build from the Render dashboard (Deploys).

---

## Component details

### Backend: `backend/app/`

#### Application factory (`__init__.py`)
- `create_app(config_object=None)` loads config from `get_config()` (by `FLASK_ENV`), **refuses to start without a `SECRET_KEY`**, enables CORS for all origins, sets up MongoDB, registers JSON error handlers and the blueprints.
- Templates and static files come from `frontend/` (`../../frontend` relative to the package; copied to `/frontend` in the image).
- Error handlers: HTTP errors answer `{"error", "status"}`; unhandled exceptions are logged and answer `{"error": "internal server error"}` with 500.

#### Configuration (`config.py`)
- `DevelopmentConfig` (debug, dev fallback secret), `ProductionConfig` (default), `TestingConfig`.
- Variables: `FLASK_ENV`, `SECRET_KEY`, `MONGO_URI`, `MONGO_DB_NAME`. The container also reads `PORT` and `WEB_CONCURRENCY`.

#### Extensions (`extensions.py`)
- `init_mongo(app)` creates the client with a short server-selection timeout (fails fast when the database is unreachable) and sets `app.db`; `get_db()` returns it.

#### Validation (`validation.py`)
- `is_safe_identifier(value)` accepts `None` or `[A-Za-z0-9_-]{1,64}`; used for `type` and `canton`.
- `parse_nearest_args(args)` returns `(lat, lon, radius)` or raises `ValueError` with the message sent in the `400` response (finite numbers, lat -90..90, lon -180..180).

#### Services (`services/amenity_service.py`)
- `find_amenities(db, bbox, amenity_type, limit, skip)`: `$geoWithin` + `$box` for bounding boxes, `amenity` filter, pagination.
- `to_geojson()`: `FeatureCollection` of Point features; hides `location`, `load_id`, `schema_version`.
- `count_by_amenity()`, `count_by_canton()`: `$match` / `$group` / `$sort` pipelines.
- `stats_by_canton()`: canton totals, amenity and category breakdowns, plus `main_per_km2` from rounded static canton areas.

#### Services (`services/nearest_service.py`)
- `find_nearest(db, lat, lon, radius_m)`: `$geoNear` on the 2dsphere index, filtered by `category` (`main`, then `fallback` if empty), limited to 10, distance rounded to metres.

#### Routes (`routes/`)
- `pages.py`: `GET /` renders `index.html`; `GET /health` pings MongoDB (200 or 503).
- `amenities.py`: `GET /api/amenities` (`bbox`, `type`, `category` `main`|`fallback`, `limit` 1-5000 default 2000, `skip`), `GET /api/amenities/types`.
- `nearest.py`: `GET /api/nearest` (`lat`, `lon`, `radius` in metres, 1-50000, default 2000). Returns up to 10 `main` points as GeoJSON, nearest first, each with `properties.distance_m`. If no `main` point is within the radius, `fallback` points are returned instead and the collection carries `"fallback": true`. With `category` (`main`, `fallback`, `all`) exactly those points are returned (`all` mixed by distance), without the automatic fallback; the map's nearby list uses this to follow the checked categories. `filter` (repeatable) narrows the result: `bottle` and `wheelchair` need an explicit `yes`, `year_round` and `free` only drop points tagged seasonal or with a fee; `wheelchair` also applies to fallback points, the others only to main points. The map applies the same rules in the browser (`filters.js`). Missing or invalid parameters answer `400`.
- `stats.py`: `GET /api/stats/by-amenity` (`canton`) and `GET /api/stats/by-canton` (`type`) remain available. `GET /api/stats?group_by=canton` returns canton totals, amenity/category breakdowns, and main points per km² using static canton areas; unsupported or missing `group_by` returns HTTP 400 with an `error` object.

#### Document shape
```json
{
  "osm_id": 201499848,
  "type": "node",
  "amenity": "drinking_water",
  "category": "main",
  "name": "Froschbrunnen",
  "canton": "AG",
  "location": { "type": "Point", "coordinates": [8.0518192, 47.3866] },
  "tags": { "bottle": "yes" },
  "schema_version": 1,
  "load_id": 1791747488
}
```

### Frontend: `frontend/`

- `templates/index.html`: page with a type dropdown, a status line, the map and a statistics section; loads jQuery, Leaflet, Chart.js, then `map.js`, `charts.js`, `app.js`.
- `app.js`: fills the dropdown from `/api/amenities/types` (default `drinking_water`); loads the points of the visible area from `/api/amenities?type=&bbox=&limit=5000` on load, on every pan/zoom and when the type changes; loads `/api/stats/by-canton?type=` for the chart; shows a status line (counts, "zoom in" when the limit is reached) and an error message when a request fails.
- `map.js`: Leaflet map centered on Switzerland (zoom 8) with OSM tiles; circle markers coloured by `category` (blue `main`, orange `fallback`); popups are built from text nodes because OSM names are user data.
- `charts.js`: Chart.js bar chart of points per canton.
- `static/css/style.css`: layout and styling.

The frontend is deliberately simple (no framework, no clustering). It was checked in a headless browser against the seeded local stack: dropdown, viewport loading, popups, chart and error-free console.

### Data pipeline: `backend/data_import/`

OSM data reaches MongoDB through a committed snapshot, so the deployed app never depends on Overpass.

- **`amenity_types.py`** is the single source of truth: main types (`drinking_water`, `water_point`), fallback types (`bar`, `pub`, `cafe`, `restaurant`, `supermarket`, the last from `shop=supermarket`), `classify()` and the tag whitelist that keeps the Atlas footprint small.
- **`fetch_osm.py`** (rare, run by a developer) queries Overpass once per canton (26) and per amenity type (7), joins and de-duplicates the results, reduces ways and relations to their `center`, and writes `data/amenities.geojson.gz`. Separate small queries avoid the timeouts of one large query; it prefers `overpass.osm.ch` and falls back to `overpass-api.de`, retries with backoff, sends a descriptive `User-Agent`, and caches finished queries in `data/.fetch_cache/` so an interrupted run resumes. The snapshot is only written when every query succeeded.
- **`load_to_mongo.py`** reads the snapshot, maps features to documents, upserts by (`type`, `osm_id`) in batches of 5000, then prunes documents from earlier loads. It creates the database, collection and indexes if they do not exist. The same code loads local MongoDB and Atlas; the target comes from `MONGO_URI` and `MONGO_DB_NAME`.

Current snapshot: 45,035 features (15,217 main, 29,818 fallback), all 26 cantons.

---

## Data flow

### Query flow
1. Browser loads `GET /` and receives `index.html` and the static assets.
2. `app.js` loads the types, then the points of the visible area and the canton statistics from the API.
3. Routes validate parameters and call `amenity_service`.
4. The service queries MongoDB (geospatial filter, aggregation) and the route returns JSON or GeoJSON.

### Data load flow
1. Occasionally a developer refreshes the snapshot with `fetch_osm.py` and commits `data/amenities.geojson.gz`.
2. `docker compose --profile seed run --rm seed` (local) or the loader with the Atlas URI (production) upserts it and creates indexes.
3. The API then returns the data.

---

## Key patterns and decisions

1. **Service layer:** routes validate and delegate; MongoDB queries live in `amenity_service.py`.
2. **App factory:** `create_app(config_object)` lets tests use a container-backed config.
3. **Geospatial index:** `location` is a GeoJSON Point with a 2dsphere index; bounding-box queries use `$geoWithin`.
4. **Snapshot instead of runtime import:** the loader is idempotent and the data is versioned in git; refreshes are explicit.
5. **Fail loudly in production:** missing `SECRET_KEY` stops the app; an unreachable database fails `/health`.
6. **One image, three setups:** the same Dockerfile serves dev (builder stage, hot reload), the local demo (runtime) and Render (runtime).
7. **Environment-based configuration:** secrets only through environment variables (Render dashboard, `.env` locally); `.env.local` is git-ignored.

---

## Security notes

- `SECRET_KEY` is required in production; Render generates it.
- CORS is open (`CORS(app)`) because the API is public and read-only.
- Query parameters are validated (`bbox`, `limit`, `skip`, identifier allow-list); MongoDB queries are built from typed values, not string concatenation.
- The Atlas user is a database user with password; network access is limited to Render's ranges and developer IPs.
- No authentication or user data exists; there are no forms, so CSRF protection is not needed.

---

## Known issues

1. **The map shows at most 5,000 points per view** (API maximum), while there are 15,217 main points. Zoomed out, the status line asks the user to zoom in; clustering or server-side thinning would remove that limit.
2. **No frontend tests.** The frontend is only covered by a template smoke test (`test_index_has_the_elements_the_scripts_need`) and manual or headless-browser checks.
3. **`/health` includes the database.** A MongoDB outage makes Render restart the service. This is intended to stop broken deploys, but a plain liveness route could be added.
4. **`models/amenity.py` is unused.** It documents the schema but nothing imports it.
5. **Free-tier behaviour.** Render's free instance sleeps when idle (the first request can take about a minute); Atlas M0 has no managed backups and pauses after long inactivity.

---

## Future extensions

1. `/api/nearest?lat&lon&radius`: nearest main point within a radius, otherwise nearest fallbacks, with straight-line distance and route.
2. Marker clustering for the map and a fallback layer toggle.
3. Migration scaffolding using `schema_version`, and a backup routine for Atlas.
4. More amenity types (toilets) through `amenity_types.py` and a snapshot refresh.
