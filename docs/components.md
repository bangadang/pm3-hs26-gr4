# Project Structure & Components

Describes the code on `main`. See [architecture/architecture.md](architecture/architecture.md) for the design and deployment, and [deployment/runbook.md](deployment/runbook.md) for operations.

## Directory Tree

```
.
├── .github/workflows/ci.yml     # CI: `test` and `docker` jobs
├── backend/
│   ├── Dockerfile               # Multi-stage web image (build context = repo root)
│   ├── app/                     # Flask package + its uv project
│   │   ├── __init__.py          # create_app(): config, CORS, blueprints, JSON error handlers
│   │   ├── config.py            # Development / Production / Testing config classes
│   │   ├── extensions.py        # MongoDB client setup (init_mongo, get_db)
│   │   ├── validation.py        # is_safe_identifier() for query parameters
│   │   ├── pyproject.toml       # Python dependencies (uv project)
│   │   ├── uv.lock
│   │   ├── models/amenity.py    # Schema reference (build_amenity_doc, is_valid); not used by the loader
│   │   ├── routes/
│   │   │   ├── pages.py         # GET /, GET /statistik, GET /health
│   │   │   ├── amenities.py     # GET /api/amenities, /api/amenities/types
│   │   │   ├── nearest.py       # GET /api/nearest
│   │   │   └── stats.py         # GET /api/stats and /api/stats/* (statistics page)
│   │   └── services/
│   │       ├── amenity_service.py   # Queries, aggregations, GeoJSON conversion, canton/municipality stats
│   │       ├── nearest_service.py   # Nearest-point search, filters, exclusions
│   │       └── tag_values.py        # Value classes per OSM tag, data-quality checks
│   ├── data_import/
│   │   ├── amenity_types.py     # Main/fallback types, classify(), tag whitelist
│   │   ├── fetch_osm.py         # Overpass -> data/amenities.geojson.gz (rare refresh)
│   │   ├── municipalities.py    # Municipality/canton boundaries, point -> municipality (shapely)
│   │   └── load_to_mongo.py     # Snapshot -> MongoDB (upsert + prune, indexes)
│   └── tests/                   # pytest + testcontainers (see backend/tests/README.md)
├── data/
│   ├── amenities.geojson.gz     # Committed snapshot (45,147 features, 2,114 municipalities)
│   └── README.md
├── docs/                        # This documentation
├── frontend/
│   ├── templates/               # base.html, index.html (map), statistik.html (Jinja2; libraries from CDNs)
│   └── static/                  # css/style.css, js/*.js (one file per part of the page, no build step)
├── docker-compose.yml           # mongo, web, seed (profile `seed`)
├── docker-compose.override.yml  # Dev overrides: hot reload, debug, open port
├── render.yaml                  # Render Blueprint (production definition)
├── .dockerignore  .env.example  .gitattributes  .python-version
└── README.md
```

---

## Layer-by-Layer Breakdown

### Layer 1: Frontend (client-side)

| File | Purpose |
|------|---------|
| `base.html` | Shared layout: header (logo, navigation Karte/Statistik), skip link, fonts, jQuery and `common.js` |
| `index.html` | Map page: search and location in the header, sidebar (categories, filters, nearby list), map, phone sheet and tab bar; requests the position in `<head>` (`window.earlyLocation`) |
| `statistik.html` | Statistics page: filters (type, reference size), KPI cards, canton chart with highlights, fallback ratio per canton and language region, attribute completeness and values, municipality rankings, data quality |
| `common.js` | `getJson`, `formatCount`, `formatDistance`, `element()`/`listItem()` (DOM from text only), `showMessage()`, status line and load errors |
| `app.js` | Wires the map page: loads all drinking-water points (paged, 5,000 per request), gastronomy & shops per visible area from zoom 12, category counts; status line and map hints; `?focus=node/123` opens that point |
| `map.js` | Leaflet map, one marker-cluster layer per category, drop markers and square markers with a symbol per fallback type, foldable legend, `markerIndex`, `applyFilters()` |
| `popup.js` | Popup content (known tags only, address, route and OSM links), built from text nodes |
| `filters.js` | Filter chips and canton select; same rules as `FILTERS` in `nearest_service.py`; canton in the URL |
| `location.js` | Automatic location on load and "Mein Standort", or a position picked on the map; blue dot and accuracy circle; `userLocation` |
| `nearby.js` | "In der Nähe" list from `/api/nearest` (checked categories and filters), dashed line to the chosen point |
| `search.js` | Place search with Nominatim (Switzerland, German, one request per second, on Enter) |
| `sidebar.js` | Category checkboxes and counts |
| `mobile.js` | Phone layout: map/list tabs, sheet with the nearest point, walking time |
| `charts.js`, `stats.js` | Statistics page: Chart.js bar charts, filter state, KPIs and all sections; everything except the per-type details is calculated in the browser from one `/api/stats?group_by=canton` request |
| `style.css` | Design tokens from the mockup layout |

No framework and no build step. Popups and lists are built with `textContent`, never from HTML strings, because names and tags are OSM user data.

---

### Layer 2: Backend (server-side)

#### Routes

| Blueprint | Route | Parameters | Purpose |
|-----------|-------|-----------|---------|
| `pages` | `GET /` | `canton` (optional, filters the map), `focus` (optional, `node/123`: opens that point) | Render `index.html` (map) |
| `pages` | `GET /statistik` | | Render `statistik.html` |
| `pages` | `GET /health` | | `{"status": "ok"}`, or 503 `{"status": "degraded"}` when MongoDB does not answer a ping |
| `amenities` | `GET /api/amenities` | `bbox=minLon,minLat,maxLon,maxLat`, `type`, `category` (`main` or `fallback`), `limit` (1-5000, default 2000), `skip` (>= 0) | GeoJSON `FeatureCollection` |
| `amenities` | `GET /api/amenities/types` | | Sorted list of distinct `amenity` values |
| `stats` | `GET /api/stats/by-amenity` | `canton` | `[{"amenity", "count"}]`, descending |
| `stats` | `GET /api/stats/by-canton` | `type` | `[{"canton", "count"}]`, descending |
| `stats` | `GET /api/stats` | `group_by=canton` (required) | Per canton: `total`, `by_amenity`, `by_category`, `wheelchair_by_amenity`, `area_km2`, `population`, `main_per_km2` |
| `stats` | `GET /api/stats/meta` | | `{"osm_base", "fetched_at", "loaded_at"}` (each may be `null`) |
| `stats` | `GET /api/stats/completeness` | `type` | `{"total", "tags": {tag: count}}`: points that have each tag |
| `stats` | `GET /api/stats/tag-values` | `type` | `{"total", "tags": {tag: {"classes": [{"key", "label", "tone", "count"}], "other", "missing"}}}` (value classes from `tag_values.VALUE_CLASSES`) |
| `stats` | `GET /api/stats/by-municipality` | `type`, `limit` (1-50, default 10) | `[{"municipality", "canton", "count"}]`, descending |
| `stats` | `GET /api/stats/municipalities-without-water` | `limit` (1-50, default 10) | `{"total", "without_main", "by_canton", "items": [{"municipality", "canton", "fallback"}]}` |
| `stats` | `GET /api/stats/data-quality` | | Main points: `total`, `named`, `described`, `not_drinkable`, `not_public`, `not_drinkable_items`, `unusual_values` |
| `nearest` | `GET /api/nearest` | `lat`, `lon` (required), `radius` in m (1-50000, default 2000), `category` (`main`, `fallback` or `all`), `filter` (repeatable: `bottle`, `wheelchair`, `year_round`, `free`) | GeoJSON `FeatureCollection` of up to 10 points, nearest first, `properties.distance_m`. Without `category`: `main` points, or `fallback` points with top-level `"fallback": true` when none is in the radius. With `category`: exactly those points (`all` mixes both by distance), no automatic fallback. Never returns points OSM marks as not drinkable or not public (`nearest_service.EXCLUSIONS`) |

Invalid parameters answer `400` with `{"error": ...}`. `type` and `canton` must match `[A-Za-z0-9_-]{1,64}` (`validation.is_safe_identifier`). Unknown routes and unhandled exceptions also answer with JSON (`404`/`500`), registered in `create_app`.

#### Services (`services/`)

`amenity_service.py`

| Function | Purpose |
|----------|---------|
| `find_amenities(db, bbox, amenity_type, limit, skip, category)` | `find` with optional `$geoWithin`/`$box`, `amenity` and `category` filters |
| `to_geojson(amenities)` | `FeatureCollection`; drops documents without coordinates; hides `location`, `load_id` and `schema_version` from the properties |
| `count_by_amenity(db, canton)` | Aggregation grouped by `amenity` |
| `count_by_canton(db, amenity_type)` | Aggregation grouped by `canton` |
| `stats_by_canton(db)` | Per canton: totals, breakdowns, `wheelchair` tags per type, area and population (`CANTON_AREAS_KM2`, `CANTON_POPULATION`), `main_per_km2` |
| `tag_completeness(db, amenity_type)` | Points that have each tag of `COMPLETENESS_TAGS` |
| `top_municipalities(db, amenity_type, limit)` | Municipalities (with canton) with the most points |
| `municipalities_without_water(db, limit)` | Municipalities without a `main` point, per canton and ranked by fallback places |
| `import_info(db)` | The `meta` document: `osm_base`, `fetched_at`, `loaded_at` |

`nearest_service.py`

| Item | Purpose |
|------|---------|
| `find_nearest(db, lat, lon, radius_m, category, filters)` | `$geoNear`, up to `MAX_RESULTS` (10), automatic fallback without `category` |
| `CATEGORY_CHOICES` | `main`, `fallback`, `all` |
| `FILTERS` | `bottle`, `wheelchair`, `year_round`, `free`: query condition and the categories each applies to |
| `EXCLUSIONS` | Never suggested: not drinkable (main) or not public (both categories) |

`tag_values.py`

| Item | Purpose |
|------|---------|
| `VALUE_CLASSES` | Per tag (`drinking_water`, `bottle`, `fee`, `access`, `seasonal`, `wheelchair`) the value classes with label and tone |
| `classify(tag, value)` | Class key of a value, or `None` if unusual |
| `tag_value_classes(db, amenity_type)` | Counts per class, other and missing; top values of `fountain` |
| `data_quality(db)` | Named, described, not drinkable, not public, unusual values (main points) |
| `NOT_DRINKABLE_VALUES`, `NOT_PUBLIC_VALUES` | Shared with `EXCLUSIONS` and mirrored in `popup.js` |

#### Models

`models/amenity.py` documents the expected document shape (`REQUIRED_FIELDS`, `build_amenity_doc`, `is_valid`). Nothing imports it at the moment: the loader builds documents itself in `feature_to_document`, so treat it as a schema reference.

#### Extensions and config

| Item | Description |
|------|-------------|
| `init_mongo(app)` | Creates the `MongoClient` (short server-selection timeout, so a missing database fails fast) and attaches `app.db` |
| `get_db(app=None)` | Returns the database of the current app |

| Class | `FLASK_ENV` | Notes |
|-------|-------------|-------|
| `DevelopmentConfig` | `development` | `DEBUG=True`; `SECRET_KEY` falls back to a dev value |
| `ProductionConfig` | `production` (default) | `DEBUG=False`; **no `SECRET_KEY` default: `create_app` raises if it is missing** |
| `TestingConfig` | `testing` | Fixed test secret and test database; the test suite overrides `MONGO_URI` with a container |

Environment variables: `SECRET_KEY`, `MONGO_URI`, `MONGO_DB_NAME`, `FLASK_ENV`, plus `PORT` and `WEB_CONCURRENCY` for the container.

---

### Layer 3: Database (MongoDB)

Database `osm` (local MongoDB container, or Atlas in production) with three collections.

**`amenities`**

| Field | Type | Notes |
|-------|------|-------|
| `osm_id` | Int | OSM id; unique together with `type` |
| `type` | String | `node`, `way` or `relation` |
| `amenity` | String | `drinking_water`, `water_point`, `bar`, `pub`, `cafe`, `restaurant`, `supermarket` |
| `category` | String | `main` (drinking water sources) or `fallback` |
| `name` | String / null | |
| `canton` | String | Two-letter code from the per-canton fetch (e.g. `ZH`) |
| `municipality` | String / null | Name of the municipality containing the point |
| `municipality_bfs` | Int / null | Its BFS number |
| `location` | GeoJSON Point | `{type: "Point", coordinates: [lon, lat]}` |
| `tags` | Object | Whitelisted OSM tags only |
| `schema_version` | Int | Currently `1` |
| `load_id` | Int | Time (ns) of the load that wrote the document (used to prune old data) |

Indexes (created by `load_to_mongo.py`): unique `(type, osm_id)`, `location` 2dsphere, `amenity`, `category`, `(canton, amenity)`, `(municipality, amenity)`, `(municipality_bfs, category)`.

**`municipalities`**: all Swiss municipalities from the snapshot, `{_id: <BFS number>, name, canton, load_id}`; replaced on every load that has a municipality list.

**`meta`**: one document `{_id: "amenities", osm_base, fetched_at, loaded_at}`, shown as "Datenstand" on `/statistik`.

---

### Layer 4: Data import (`backend/data_import/`)

A committed GeoJSON snapshot, loaded into MongoDB by one loader (local and Atlas).

| Step | Input | Tool | Output | Operation |
|------|-------|------|--------|-----------|
| Fetch (rare) | Overpass API (`overpass.osm.ch`, fallback `overpass-api.de`) | `fetch_osm.py` | `data/amenities.geojson.gz` | One query per canton and amenity type (26 x 7), plus municipality boundaries per canton (26) and the canton boundaries (1): 209 requests, joined and de-duplicated, resumable via `data/.fetch_cache/` |
| Assign municipality | boundary relations | `municipalities.py` (shapely) | `municipality`, `municipality_bfs` per feature, `metadata.municipalities` | Point-in-polygon; only municipalities with a BFS number; canton from an inner point |
| Load | snapshot | `load_to_mongo.py` | `amenities`, `municipalities`, `meta` | Upsert by (type, osm_id), prune documents from older loads, create indexes |

`amenity_types.py` is the shared list of types and tags. Local load: `docker compose --profile seed run --rm seed`. See the [runbook](deployment/runbook.md).

---

### Layer 5: Build, CI and deployment

| Piece | Purpose |
|-------|---------|
| `backend/Dockerfile` | Builder stage (uv) and slim runtime stage; copies `frontend/` to `/frontend`; gunicorn on `$PORT` |
| `docker-compose.yml` / `.override.yml` | Local services; the override gives hot reload |
| `.github/workflows/ci.yml` | `test` (pytest) and `docker` (compose config, dev and production image builds, smoke test) |
| `render.yaml` | Render web service, deploys `main` after CI passes |
| Branch protection | `main` requires a PR and the `test` and `docker` checks |

---

## Request flow

```
Browser ──GET /──▶ Flask (pages.index) ──▶ index.html + static JS/CSS
Browser ──GET /api/...──▶ routes (validate params) ──▶ amenity_service / nearest_service / tag_values ──▶ MongoDB
                          └── JSON / GeoJSON ◀──────────────────────────────────────────────────────────┘
Render/Docker ──GET /health──▶ pages.health ──▶ MongoDB ping
```

---

## Quick reference: adding a filter

Example: a nearby filter `named` (only points with a name).

1. **Service** (`services/nearest_service.py`): add `"named": ({"tags.name": {"$exists": True}}, ("main", "fallback"))` to `FILTERS`. The route accepts every key of `FILTERS`, so `routes/nearest.py` needs no change.
2. **Tests** (`backend/tests/test_nearest.py`): add a case with the `seed_amenities` fixture (`conftest.py`), including a mixed `category=all` request.
3. **Frontend**: add a chip (`data-filter="named"`) to `index.html` and the same rule to `FILTER_RULES` in `filters.js`; the map applies it to the markers, and `nearby.js` sends active filters to `/api/nearest`.
4. **Index**: none needed for a filter inside `$geoNear`; the 2dsphere index does the work.

For a filter on `/api/amenities`, add the argument to `find_amenities` in `amenity_service.py`, read and validate it in `routes/amenities.py` (`is_safe_identifier` for identifiers), and test it in `test_routes.py` and `test_amenity_service.py`.

---

## Component status

| Component | Status | Notes |
|-----------|--------|-------|
| Backend routes and services | Working | Validated parameters, JSON errors, 147 tests (unit + integration) |
| Database and loader | Working | Snapshot of 45,147 points and 2,114 municipalities; idempotent load |
| Docker, CI, deployment | Working | Merge to `main` -> CI -> Render deploy |
| Map page | Working | Clustered map, categories and filters, location, nearby list, search, phone layout; checked in a headless browser; no frontend tests |
| Nearest-point search and fallbacks | Working | `GET /api/nearest` and the "In der Nähe" list |
| Statistics page | Working | All sections filled; a click on a canton bar does not open the map yet |

---

## Common operations

```bash
# Dev stack with hot reload
docker compose up
docker compose logs -f web

# Load the committed snapshot into the local MongoDB
docker compose --profile seed run --rm seed

# Tests
uv run --project backend/app pytest -q

# Inspect the local database
docker compose exec mongo mongosh -u admin -p changeme --authenticationDatabase admin osm --eval "db.amenities.countDocuments()"
```
