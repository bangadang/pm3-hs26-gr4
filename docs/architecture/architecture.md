# Architecture

## Overview

OSM Drinking Water Finder is a Flask web application that serves OpenStreetMap points for Switzerland (drinking water, plus fallback places such as cafes and supermarkets) from MongoDB, with a Leaflet map and Chart.js statistics in the browser.

**Stack**
- **Backend:** Flask 3 (Python 3.12), PyMongo, gunicorn in containers
- **Frontend:** Jinja2 templates + vanilla JavaScript (Leaflet 1.9.4 with Leaflet.markercluster 1.5.3, Chart.js 4.4.4, jQuery 3.7.1 from CDNs); place search via Nominatim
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
   ├─ routes: pages (/, /statistik, /health), amenities (/api/amenities...),
   │          nearest (/api/nearest), stats (/api/stats...)
   ├─ validation (query parameters) and JSON error handlers
   └─ services: amenity_service (queries, aggregations, GeoJSON),
                nearest_service ($geoNear, fallback, filters),
                tag_values (value classes, data quality)
   │  PyMongo (TLS, mongodb+srv)
   ▼
 MongoDB Atlas  ─ database `osm`
   amenities       indexes: unique (type, osm_id), location 2dsphere, amenity, category,
                            (canton, amenity), (municipality, amenity), (municipality_bfs, category)
   municipalities  all Swiss municipalities (_id = BFS number, name, canton)
   meta            one document: OSM data date, fetch time, load time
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
- `find_amenities(db, bbox, amenity_type, limit, skip, category)`: `$geoWithin` + `$box` for bounding boxes, `amenity` and `category` filters, pagination.
- `to_geojson()`: `FeatureCollection` of Point features; hides `location`, `load_id`, `schema_version`.
- `count_by_amenity()`, `count_by_canton()`: `$match` / `$group` / `$sort` pipelines.
- `stats_by_canton()`: per canton the total, amenity and category breakdowns, points with a `wheelchair` tag per type, `area_km2` and `population` (static tables `CANTON_AREAS_KM2`, `CANTON_POPULATION` from BFS figures) and `main_per_km2`.
- `tag_completeness()`: how many points (of one type or all) have each tag in `COMPLETENESS_TAGS`.
- `top_municipalities()`: municipalities with the most points, grouped with the canton (names are not unique).
- `municipalities_without_water()`: municipalities from the `municipalities` collection without a `main` point, per canton and ranked by fallback places.
- `import_info()`: `osm_base`, `fetched_at`, `loaded_at` from the `meta` collection.

#### Services (`services/nearest_service.py`)
- `find_nearest(db, lat, lon, radius_m, category, filters)`: `$geoNear` on the 2dsphere index, limited to 10, distance rounded to metres. Without `category`: `main` points, then `fallback` if none is in the radius. With `category` (`main`, `fallback`, `all`): exactly those.
- `FILTERS`: attribute filters and the categories they apply to (mirrored by `frontend/static/js/filters.js`).
- `EXCLUSIONS`: points OSM marks as not drinkable (`drinking_water=no`, `untreated`, ...) or not public (`access=private`/`no`) are never suggested; they stay on the map, where the popup explains why.

#### Services (`services/tag_values.py`)
- `VALUE_CLASSES`: for `drinking_water`, `bottle`, `fee`, `access`, `seasonal`, `wheelchair` the accepted OSM values grouped into a few classes with a German label and a tone (positive, limited, negative). `fountain` is shown as a distribution of its most common values instead.
- `tag_value_classes()`: count per class, other (unusual) values and missing tags, optionally for one type.
- `data_quality()`: for main points the share with a name or other tags, the points tagged not drinkable or not public (with a list for the statistics page) and all unusual values.

#### Routes (`routes/`)
- `pages.py`: `GET /` renders `index.html` (map), `GET /statistik` renders `statistik.html`; `GET /health` pings MongoDB (200 or 503).
- `amenities.py`: `GET /api/amenities` (`bbox`, `type`, `category` `main`|`fallback`, `limit` 1-5000 default 2000, `skip`), `GET /api/amenities/types`.
- `nearest.py`: `GET /api/nearest` (`lat`, `lon`, `radius` in metres, 1-50000, default 2000). Returns up to 10 `main` points as GeoJSON, nearest first, each with `properties.distance_m`. If no `main` point is within the radius, `fallback` points are returned instead and the collection carries `"fallback": true`. With `category` (`main`, `fallback`, `all`) exactly those points are returned (`all` mixed by distance), without the automatic fallback; the map's nearby list uses this to follow the checked categories. `filter` (repeatable) narrows the result: `bottle` and `wheelchair` need an explicit `yes`, `year_round` and `free` only drop points tagged seasonal or with a fee; `wheelchair` also applies to fallback points, the others only to main points. The map applies the same rules in the browser (`filters.js`). Missing or invalid parameters answer `400`.
- `stats.py`: `GET /api/stats?group_by=canton` (the base of the statistics page; any other `group_by` answers 400), `GET /api/stats/meta`, `/completeness` (`type`), `/tag-values` (`type`), `/by-municipality` (`type`, `limit` 1-50), `/municipalities-without-water` (`limit` 1-50), `/data-quality`, plus the older `/by-amenity` (`canton`) and `/by-canton` (`type`). Response shapes: see the routes table in [../components.md](../components.md).

#### Document shape
```json
{
  "osm_id": 201499848,
  "type": "node",
  "amenity": "drinking_water",
  "category": "main",
  "name": "Froschbrunnen",
  "canton": "AG",
  "municipality": "Aarau",
  "municipality_bfs": 4001,
  "location": { "type": "Point", "coordinates": [8.0518192, 47.3866] },
  "tags": { "bottle": "yes" },
  "schema_version": 1,
  "load_id": 1795691819123456789
}
```

### Frontend: `frontend/`

Two pages share `templates/base.html` (header with logo, navigation, skip link, `lang="de-CH"`): the map at `/` (`index.html`) and the statistics at `/statistik` (`statistik.html`). Libraries come from CDNs: jQuery 3.7.1, Leaflet 1.9.4 with the plugin Leaflet.markercluster 1.5.3, Chart.js 4.4.4 (statistics only). The scripts are plain files without a build step; each covers one part of the map page:

- `common.js`: `getJson`, number and distance format, `element()` for safe DOM building, messages and status line (both pages).
- `index.html` (inline in `<head>`): asks for the position right away (`window.earlyLocation`, fast network fix), while the libraries are still loading.
- `map.js`: Leaflet map, one cluster layer per category (`main` drop markers, `fallback` brown squares with a symbol per type), foldable legend (folded on the phone), `markerIndex` by `type/osm_id`, `applyFilters()`.
- `popup.js`: popup of a point (name, type, OSM reference, known tags only, address, route and OSM links). Built from text nodes, never HTML, because OSM data is user data.
- `filters.js`: chips (bottle, wheelchair, year-round, free) and canton; the rules mirror `FILTERS` in `nearest_service.py`. The canton is kept in the URL (`/?canton=ZH`).
- `location.js`: "Mein Standort" and the automatic location on page load; a GPS fix afterwards only refines the dot. Alternatively the user picks the position with one click on the map.
- `nearby.js`: "In der Nähe" list from `/api/nearest` for the checked categories and filters, straight dashed line to the chosen point.
- `search.js`: place search with Nominatim (Switzerland, German, at most one request per second, only on Enter).
- `sidebar.js`: category checkboxes and counts.
- `mobile.js`: phone layout
- `app.js`: wires everything together and loads the data.
- `charts.js`, `stats.js`: statistics page. One `/api/stats?group_by=canton` request is the base for the KPIs, the canton chart (absolute, per 10,000 inhabitants or per 100 km²) and the fallback ratio per canton and language region, all calculated in the browser; completeness, tag values and municipality rankings are requested per selected type; data quality, municipalities without water and the data date are requested once. Points in the data-quality list link to the map (`/?focus=node/123`).
- `static/css/style.css`: design tokens from the mockup as CSS variables.

The frontend has no automated browser tests; it was checked in headless Edge (Chrome DevTools Protocol) against the seeded local stack, desktop and 390 px phone width.

### Data pipeline: `backend/data_import/`

OSM data reaches MongoDB through a committed snapshot, so the deployed app never depends on Overpass.

- **`amenity_types.py`** is the single source of truth: main types (`drinking_water`, `water_point`), fallback types (`bar`, `pub`, `cafe`, `restaurant`, `supermarket`, the last from `shop=supermarket`), `classify()` and the tag whitelist that keeps the Atlas footprint small.
- **`fetch_osm.py`** (rare, run by a developer) queries Overpass once per canton (26) and per amenity type (7), plus once per canton for the municipality boundaries and once for the canton boundaries (209 requests), joins and de-duplicates the results, reduces ways and relations to their `center`, and writes `data/amenities.geojson.gz`. Separate small queries avoid the timeouts of one large query; it prefers `overpass.osm.ch` and falls back to `overpass-api.de`, retries with backoff, sends a descriptive `User-Agent`, and caches finished queries in `data/.fetch_cache/` so an interrupted run resumes. The snapshot is only written when every query succeeded. A top-level `metadata` member carries the OSM data date (`osm_base`), the fetch time (`fetched_at`) and the list of all Swiss municipalities.
- **`municipalities.py`** turns the boundary relations into polygons (shapely, a dev dependency: only the fetch needs it) and assigns every point the municipality it lies in (`municipality`, `municipality_bfs`). Only municipalities with a `swisstopo:BFS_NUMMER` tag count as Swiss; each one's canton is the canton boundary containing an inner point. The boundaries stay in the untracked fetch cache.
- **`load_to_mongo.py`** reads the snapshot, maps features to documents, upserts by (`type`, `osm_id`) in batches of 5000, then prunes documents from earlier loads. It also replaces the `municipalities` collection and writes the `meta` document (`osm_base`, `fetched_at`, `loaded_at`). It creates the database, collections and indexes if they do not exist. The same code loads local MongoDB and Atlas; the target comes from `MONGO_URI` and `MONGO_DB_NAME`.

Current snapshot: 45,147 features (15,292 main, 29,855 fallback), all 26 cantons, 2,114 municipalities (86 points, mostly in OW and AI, have no municipality because no boundary polygon contains them).

---

## Data flow

### Query flow
1. Browser loads `GET /` and receives `index.html` and the static assets; the position is requested at the same time.
2. `app.js` loads all drinking-water points, the category counts (`/api/stats?group_by=canton`) and, once the position is known, the nearby points (`/api/nearest`). Gastronomy and shops are loaded per visible area when switched on.
3. Routes validate parameters and call a service (`amenity_service`, `nearest_service`, `tag_values`).
4. The service queries MongoDB (geospatial filter, aggregation) and the route returns JSON or GeoJSON.

### Data load flow
1. Occasionally a developer refreshes the snapshot with `fetch_osm.py` and commits `data/amenities.geojson.gz`.
2. `docker compose --profile seed run --rm seed` (local) or the loader with the Atlas URI (production) upserts it and creates indexes.
3. The API then returns the data.

---

## Key patterns and decisions

1. **Service layer:** routes validate and delegate; MongoDB queries live in `services/` (`amenity_service.py`, `nearest_service.py`, `tag_values.py`).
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

1. **Large first load.** All 15,292 main points are loaded at start (about 3.4 MB, Flask does not compress responses). On Render's free tier this can take a few seconds; response compression or a slimmer point format would help.
2. **No frontend tests.** The frontend is only covered by template smoke tests (`test_routes.py`) and manual or headless-browser checks.
3. **Static reference figures.** Canton areas and populations are hard-coded tables in `amenity_service.py` (BFS 2023); they have to be updated by hand.
4. **External services in the browser.** The place search depends on Nominatim (fair-use limits) and the map on the OSM tile servers; the location only works over HTTPS or on localhost.
5. **`/health` includes the database.** A MongoDB outage makes Render restart the service. This is intended to stop broken deploys, but a plain liveness route could be added.
6. **`models/amenity.py` is unused.** It documents the schema but nothing imports it.
7. **Free-tier behaviour.** Render's free instance sleeps when idle (the first request can take about a minute); Atlas M0 has no managed backups and pauses after long inactivity.

---

## Future extensions

1. A click on a bar of the canton chart opens the map for that canton (`/?canton=XX`).
2. Compress API responses (or a slimmer point format) to speed up the first load.
3. Migration scaffolding using `schema_version`, and a backup routine for Atlas.
4. More amenity types (toilets) through `amenity_types.py` and a snapshot refresh.
5. Browser tests in CI (e.g. Playwright) for the map page.
