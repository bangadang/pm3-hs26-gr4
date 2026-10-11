# Architecture

## Overview

OSM Drinking Water Finder is a full-stack web application that visualizes OpenStreetMap amenity points across Switzerland on an interactive map with statistical analysis.

**Stack:**
- **Backend:** Flask (Python 3.12) with PyMongo
- **Frontend:** Jinja2 templates + vanilla JavaScript (Leaflet, Chart.js, jQuery)
- **Database:** MongoDB (geospatial queries, aggregation pipelines)
- **Data Pipeline:** Custom ETL from OpenStreetMap exports

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser (Client)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ Leaflet Map  │  │  Chart.js    │  │   jQuery     │       │
│  │ (app.js)     │  │ (charts.js)  │  │              │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
                           │
                HTTP/JSON (REST API)
                           │
┌─────────────────────────────────────────────────────────────┐
│                    Flask Application                         │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Routes Layer (blueprints)                             │ │
│  │  ├─ pages_bp: Render index.html (GET /)              │ │
│  │  ├─ amenities_bp: Query amenities (GET /api/...)     │ │
│  │  └─ stats_bp: Aggregation queries (GET /api/stats)   │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Services Layer (business logic)                       │ │
│  │  ├─ amenity_service.find_amenities()                 │ │
│  │  ├─ amenity_service.to_geojson()                     │ │
│  │  ├─ amenity_service.count_by_amenity()              │ │
│  │  └─ amenity_service.count_by_canton()               │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  Extensions Layer (database)                           │ │
│  │  └─ init_mongo() + get_db()                           │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                           │
                    PyMongo Driver
                           │
┌─────────────────────────────────────────────────────────────┐
│                       MongoDB                                │
│  Database: osm                                               │
│  Collection: amenities                                       │
│  ├─ Indexes:                                                 │
│  │  ├─ location (2dsphere) for geospatial queries          │
│  │  ├─ amenity (ascending) for filtering                   │
│  │  └─ (canton, amenity) compound for stats                │
└─────────────────────────────────────────────────────────────┘
```

---

## Component Details

### Backend: `backend/app/`

#### Application Factory (`__init__.py`)
- **Pattern:** Flask app factory
- **Benefits:** Enables testing with different configs, multiple instances, circular import avoidance
- **Responsibilities:**
  - Initialize Flask with custom template/static paths
  - Load environment-based config
  - Initialize extensions (CORS, MongoDB)
  - Register blueprints (pages, amenities, stats)

#### Configuration (`config.py`)
- **Pattern:** Environment-based config classes
- **Configs:**
  - `DevelopmentConfig`: DEBUG=True
  - `ProductionConfig`: DEBUG=False
  - `TestingConfig`: Separate test database
- **Environment variables:**
  - `FLASK_ENV`: Sets active config (default: `production`)
  - `SECRET_KEY`: Flask session secret
  - `MONGO_URI`: MongoDB connection string
  - `MONGO_DB_NAME`: Database name

#### Extensions (`extensions.py`)
- **Purpose:** Centralize third-party initialization
- **Global state:** `mongo_client` (singleton connection)
- **API:**
  - `init_mongo(app)`: Initialize on Flask app startup
  - `get_db(app=None)`: Get current app's database instance

#### Models (`models/amenity.py`)
- **Purpose:** Schema documentation (MongoDB is schemaless but benefits from clear structure)
- **Document shape:**
  ```json
  {
    "osm_id": 123456,
    "type": "node",
    "amenity": "restaurant",
    "name": "Café Zurich",
    "canton": "ZH",
    "location": { "type": "Point", "coordinates": [8.5417, 47.3769] },
    "tags": { "cuisine": "swiss", "opening_hours": "..." }
  }
  ```
- **Functions:**
  - `build_amenity_doc()`: Construct validated document
  - `is_valid()`: Check required fields

#### Services (`services/amenity_service.py`)
- **Pattern:** Business logic layer (separates queries from routes)
- **Functions:**
  - `find_amenities(db, bbox, amenity_type, limit)`: Spatial + filter queries
  - `to_geojson()`: Transform amenities to GeoJSON FeatureCollection
  - `count_by_amenity()`: Aggregation pipeline (group by amenity type)
  - `count_by_canton()`: Aggregation pipeline (group by canton)
- **MongoDB patterns:**
  - Geospatial: `$geoWithin` + `$box` for bounding box queries
  - Aggregation: `$match`, `$group`, `$sort` pipelines

#### Routes (`routes/`)
- **pages.py:** Server-side rendering
  - `GET /`: Render `index.html` with Jinja2
- **amenities.py:** API for map data
  - `GET /api/amenities?bbox=...&type=...`: List amenities as GeoJSON
  - `GET /api/amenities/types`: Dropdown filter options
- **stats.py:** API for statistics
  - `GET /api/stats/by-amenity?canton=...`: Count by amenity type
  - `GET /api/stats/by-canton?type=...`: Count by canton

---

### Frontend: `frontend/`

#### Templates (`templates/index.html`)
- **Type:** HTML5 + Jinja2 templating (server-side)
- **Structure:**
  - `<header>`: Title and description
  - `<section id="map">`: Map container (Leaflet)
  - `<section class="statistics">`: Chart container (Chart.js)
- **External dependencies:**
  - Leaflet 1.9.4 (mapping)
  - Chart.js 4.4.4 (charting)
  - jQuery 3.7.1 (DOM utilities)

#### Static Assets (`static/`)
- **css/style.css:**
  - Simple, semantic styling
  - Max-width layout (1100px)
  - Color scheme: warm earth tones
  - Map height: 560px fixed
  - Chart background: off-white with padding

- **js/app.js:** Main entry point
  - Fetches amenities and stats concurrently
  - Renders map and chart on page load
  - Error handling for failed requests

- **js/map.js:** Leaflet map logic
  - Initialize map at Switzerland center
  - Add GeoJSON layer from `/api/amenities`
  - Popup on marker click
  - Spatial bounding box query on map move

- **js/charts.js:** Chart.js visualization
  - Fetch stats from `/api/stats?group_by=city`
  - Render bar chart of amenities per city
  - Responsive canvas sizing

---

### Current data import: `backend/scripts/import_data.py`

The implemented local importer reads an Overpass JSON export, keeps nodes with
`amenity=drinking_water`, and upserts them into MongoDB. The Flask app serves
these documents via the `/api/amenities` and `/api/stats` endpoints and
exposes a `/health` endpoint that Docker health-checks probe.

#### Import contract
- **Input:** JSON with an `elements` array, such as an Overpass export.
- **Filter:** Only OSM nodes tagged `amenity=drinking_water`.
- **Output:** MongoDB `amenities` documents with `geometry` and `properties`.
- **Write behavior:** Upsert by `osm_id`, so repeated imports are safe.

The Docker Compose `data_import` service and the older `backend/data_import/`
PBF scripts describe a separate pipeline that is not the current local importer
contract.

#### Historical PBF pipeline (not currently wired)
#### Stage 1: Download (`download_data.py`)
- **Purpose:** Fetch OSM extract from Geofabrik (or custom URL)
- **Input:** Environment variable `GEOFABRIK_URL` or default (Switzerland latest)
- **Output:** `.osm.pbf` file (binary format) to `/data/` volume
- **Features:**
  - Skips if file already exists (idempotent)
  - Progress bar with `tqdm`
  - 60-second timeout
  - Error handling with stderr logging

#### Stage 2: Extract (`extract_amenities.py`)
- **Purpose:** Parse PBF file and extract amenity-tagged elements
- **Tool:** `osmium` library (C++ bindings for fast parsing)
- **Logic:**
  - Handler scans all nodes and ways
  - Filters on `amenity` tag presence
  - For ways: uses first valid node as representative point
  - Outputs JSONL (one JSON document per line) to `/data/amenities.jsonl`
- **Performance:** ~100k amenities → seconds (C++ parsing)

#### Stage 3: Load (`load_to_mongo.py`)
- **Purpose:** Bulk-load JSONL into MongoDB with indexes
- **Process:**
  - Clear existing collection (idempotent)
  - Batch insert 5000 documents at a time
  - Transform flat JSON to GeoJSON Point geometry
  - Create three indexes:
    - `location` (2dsphere): Geospatial queries
    - `amenity` (ascending): Type filtering
    - `(canton, amenity)` (compound): Stats queries
- **Output:** Fully indexed collection ready for queries

---

## Data Flow

### Query Flow (Client → Server → DB → Client)
1. Browser loads `GET /` → receives `index.html`
2. JavaScript executes `app.js`
3. Parallel fetches: `GET /api/amenities`, `GET /api/stats?group_by=city`
4. Routes invoke `amenity_service` functions
5. Service functions query MongoDB (geospatial + aggregation)
6. Results returned as JSON (GeoJSON for map, arrays for stats)
7. Leaflet renders map with markers
8. Chart.js renders statistics

### Data Import Flow (Files → Mongo → App)
1. Container start: `docker compose --profile import up data_import`
2. **Download:** Fetch `switzerland-latest.osm.pbf` → `/data/` volume
3. **Extract:** Parse PBF with osmium → `/data/amenities.jsonl`
4. **Load:** Bulk insert JSONL, create indexes → MongoDB `amenities` collection
5. App queries now return populated results

---

## Key Patterns & Decisions

### 1. **Service Layer Pattern**
- Routes never query MongoDB directly
- Business logic centralized in `amenity_service.py`
- Enables unit testing without mocking routes
- Changes to queries affect only one place

### 2. **Blueprint Organization**
- Three blueprints: pages, amenities, stats
- Amenities blueprint URL-prefixed: `/api/amenities/...`
- Stats blueprint URL-prefixed: `/api/stats/...`
- Routes are thin: extract params, call service, return JSON

### 3. **Geospatial Indexing**
- MongoDB 2dsphere index on `location` field (GeoJSON Point)
- Queries use `$geoWithin` for bounding box filtering
- Compound index `(canton, amenity)` optimizes stats aggregations

### 4. **CORS Enabled**
- `CORS(app)` allows JavaScript in browser to call API from any origin
- Enables frontend served from different domain/port than backend

### 5. **Factory Pattern for Testing**
- `create_app(config_object)` allows:
  - Tests to create instances with test config
  - Multiple parallel test runs without import-side-effects
  - Easy config swapping (dev vs prod)

### 6. **Environment-based Configuration**
- No hardcoded values in code
- All credentials/URLs via environment variables
- Docker Compose injects defaults; production can override

---

## Standards Compliance

| Aspect | Standard | Implementation |
|--------|----------|-----------------|
| **Python** | PEP 8 | Consistent naming, 4-space indent |
| **Project Structure** | Flask Best Practices | App factory, blueprints, extensions |
| **REST API** | RESTful conventions | GET for reads, query params, JSON responses |
| **Data Model** | GeoJSON RFC 7946 | `FeatureCollection` + `Point` geometries |
| **Database** | MongoDB best practices | Appropriate indexes, bulk operations, aggregation pipelines |
| **Frontend** | HTML5 / ES6+ | Semantic HTML, fetch API, async/await |
| **Security** | Flask conventions | SECRET_KEY, CORS configurable, no SQL injection (ODM) |

---

## Deployment Notes

Production deploys to **Render.com** (free tier, Docker build) talking to **MongoDB Atlas** (free M0, Frankfurt). Pushes to `main` auto-deploy. The step-by-step setup, operational runbook, and decision log live under [docs/deployment/](../deployment/).

- **Backend container:** Multi-stage build; runtime image ~49MB
  - Base: `python:3.12-slim`
  - No build tools in runtime stage
  - Healthcheck: `GET /health` (also pings MongoDB)
  - Build context is the repo root so the Dockerfile can `COPY frontend/` into the image

- **Data import container:** Multi-stage build; runtime image ~49MB
  - Osmium + MongoDB drivers only; no source code or dev tools
  - Volumes: `/data/` for PBF and JSONL files
  - **Dev-only** — in production, data is loaded ad-hoc from a dev machine via `backend/scripts/import_data.py` pointed at the Atlas URI

- **Production considerations:**
  - Set `FLASK_ENV=production` (DEBUG=False)
  - `SECRET_KEY` is auto-generated per environment (Render) or set via env var (`create_app` refuses to boot without it)
  - MongoDB credentials rotate via Atlas → Database Access; see `docs/deployment/runbook.md`
  - CORS origins locked down to the deployed URL via `CORS_ORIGINS` env var
  - Render handles TLS termination; no need to run nginx in front

---

## Future Extensions

1. **Reverse geocoding:** Populate `canton` field during data import
2. **Search filters:** More sophisticated queries (by radius, nearby amenities)
3. **Authentication:** User accounts, favorites, routes
4. **Performance:** Redis caching for stats, pagination for large result sets
5. **Mobile:** Responsive layout, PWA capabilities
6. **Admin panel:** Manual data updates, bulk edits
