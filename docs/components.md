# Project Structure & Components

## Directory Tree

```
osm-drinking-water-finder/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Flask app factory
│   │   ├── config.py            # Config classes (dev/prod/test)
│   │   ├── extensions.py        # MongoDB initialization
│   │   ├── pyproject.toml       # Python dependencies (uv)
│   │   ├── uv.lock              # Locked dependency versions
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── amenity.py       # Data schema & validation
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── amenity_service.py   # Business logic (queries, transforms)
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── pages.py         # Render index.html (GET /)
│   │       ├── amenities.py     # API endpoints (GET /api/amenities)
│   │       └── stats.py         # API endpoints (GET /api/stats)
│   ├── data_import/
│   │   ├── Dockerfile          # Multi-stage build for ETL
│   │   ├── .dockerignore
│   │   ├── download_data.py    # Stage 1: Download OSM .pbf from Geofabrik
│   │   ├── extract_amenities.py # Stage 2: Parse .pbf with osmium
│   │   └── load_to_mongo.py    # Stage 3: Bulk load to MongoDB with indexes
│   ├── Dockerfile              # Multi-stage build for web app
│   ├── .dockerignore
│   └── __init__.py
├── frontend/
│   ├── templates/
│   │   └── index.html          # HTML5 + Jinja2, loads JS/CSS
│   └── static/
│       ├── css/
│       │   └── style.css       # Semantic styling (1100px max-width)
│       └── js/
│           ├── app.js          # Main orchestration (fetch & render)
│           ├── map.js          # Leaflet map initialization & interaction
│           └── charts.js       # Chart.js statistics visualization
├── data/
│   └── README.md               # Data import documentation
├── docs/
│   ├── architecture.md         # System design & components (← you are here)
│   └── plan.md                 # Product roadmap
├── docker-compose.yml          # Multi-service orchestration
├── docker-compose.override.yml # Development overrides (DEBUG, dev deps)
├── .env.example                # Environment template
├── README.md                   # Getting started & Docker commands
└── .gitignore
```

The uv project files live under `backend/app/` (`pyproject.toml` and
`uv.lock`), not at the repository root. `backend/app/` is the single Flask
package used by both the test suite and the Docker web image.

---

## Layer-by-Layer Breakdown

### Layer 1: Frontend (Client-Side)

| File | Purpose | Type |
|------|---------|------|
| `index.html` | HTML structure, template variables, script/style includes | Markup |
| `app.js` | Fetch from API, orchestrate rendering, error handling | JavaScript |
| `map.js` | Leaflet initialization, zoom/pan, click handlers, popup | JavaScript |
| `charts.js` | Chart.js bar chart from stats API | JavaScript |
| `style.css` | Responsive layout, map height, chart styling | Stylesheet |

**Data Flow:**
1. Browser loads `GET /` → Flask renders `index.html` with Jinja2
2. Embedded `<script>` tags load app.js, map.js, charts.js
3. app.js executes: fetches `/api/amenities` + `/api/stats`
4. map.js renders GeoJSON features on Leaflet map
5. charts.js renders stats bar chart

---

### Layer 2: Backend (Server-Side)

#### Routes (HTTP Endpoints)

| Blueprint | Route | Method | Purpose |
|-----------|-------|--------|---------|
| `pages` | `/` | GET | Render index.html |
| `amenities` | `/api/amenities` | GET | Get amenities (GeoJSON) with optional filters |
| `amenities` | `/api/amenities/types` | GET | Get distinct amenity types (for dropdown) |
| `stats` | `/api/stats/by-amenity` | GET | Count amenities by type |
| `stats` | `/api/stats/by-canton` | GET | Count amenities by canton |

#### Services (Business Logic)

| Function | Inputs | Output | Purpose |
|----------|--------|--------|---------|
| `find_amenities()` | db, bbox, amenity_type, limit | `list[dict]` | Query MongoDB with spatial/type filters |
| `to_geojson()` | amenities list | `dict` | Transform to GeoJSON FeatureCollection |
| `count_by_amenity()` | db, canton (optional) | `list[dict]` | Aggregation pipeline: group by amenity |
| `count_by_canton()` | db, amenity_type (optional) | `list[dict]` | Aggregation pipeline: group by canton |

#### Models (Schema)

| Item | Description |
|------|-------------|
| `REQUIRED_FIELDS` | Set of mandatory document keys: {osm_id, type, amenity, location} |
| `build_amenity_doc()` | Constructor: transforms raw OSM data to MongoDB document |
| `is_valid()` | Validator: checks required fields present |

#### Extensions (Infrastructure)

| Item | Description |
|------|-------------|
| `mongo_client` | Global PyMongo MongoClient singleton |
| `init_mongo(app)` | Attach DB instance to Flask app on startup |
| `get_db(app=None)` | Retrieve current app's database |

#### Config (Environment)

| Class | Environment | DEBUG | Purpose |
|-------|-------------|-------|---------|
| `DevelopmentConfig` | `FLASK_ENV=development` | True | Reload on file change, error page |
| `ProductionConfig` | `FLASK_ENV=production` | False | Optimized, minimal logging |
| `TestingConfig` | `FLASK_ENV=testing` | N/A | Separate test DB, mocked credentials |

---

### Layer 3: Database (MongoDB)

#### Collection: `amenities`

| Field | Type | Index | Purpose |
|-------|------|-------|---------|
| `osm_id` | Int | — | Unique OpenStreetMap identifier |
| `type` | String | — | "node" or "way" |
| `amenity` | String | ✅ ASC | Amenity type (restaurant, fountain, etc.) |
| `name` | String | — | Human-readable name (optional) |
| `canton` | String | ✅ ASC (compound) | Swiss canton abbreviation (optional) |
| `location` | GeoJSON Point | ✅ 2DSPHERE | `{type: "Point", coordinates: [lon, lat]}` |
| `tags` | Object | — | Raw OSM tags (cuisines, opening_hours, etc.) |

**Indexes:**
```javascript
db.amenities.createIndex({ "location": "2dsphere" })           // Geospatial
db.amenities.createIndex({ "amenity": 1 })                     // Type filtering
db.amenities.createIndex({ "canton": 1, "amenity": 1 })        // Stats queries
```

---

### Layer 4: Data Import Pipeline

Three Docker stages: Download → Extract → Load

| Stage | Input | Tool | Output | Operation |
|-------|-------|------|--------|-----------|
| 1. Download | URL (Geofabrik) | `requests` + `tqdm` | `.osm.pbf` (binary) | HTTP GET with progress bar |
| 2. Extract | `.osm.pbf` | `osmium` (C++) | `.jsonl` (text) | Parse + filter on `amenity` tag |
| 3. Load | `.jsonl` | `pymongo` | MongoDB collection | Batch insert + create indexes |

**Docker Mount Points:**
- `/data/` volume shared between stages and MongoDB

---

## Component Relationships

```
┌──────────────────────────────────────────────────────┐
│  User Browser                                        │
│  ┌──────────────────────────────────────────────┐  │
│  │  index.html (Jinja2 rendered HTML)          │  │
│  │  app.js ──→ fetch("/api/amenities")        │  │
│  │  map.js ──→ fetch("/api/stats/by-cantons") │  │
│  │  charts.js ──→ render chart                │  │
│  └──────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────┘
                       │ HTTP/JSON
                       ↓
┌──────────────────────────────────────────────────────┐
│  Flask Application (create_app)                      │
│  ┌──────────────────────────────────────────────┐  │
│  │ Routes Layer                                 │  │
│  │ ├─ GET / ──→ pages_bp.index()               │  │
│  │ ├─ GET /api/amenities ──→ amenities_bp     │  │
│  │ ├─ GET /api/amenities/types ──→ amenities  │  │
│  │ ├─ GET /api/stats/by-amenity ──→ stats_bp  │  │
│  │ └─ GET /api/stats/by-canton ──→ stats_bp   │  │
│  └──────────────────────────────────────────────┘  │
│           ↓ invoke                                  │
│  ┌──────────────────────────────────────────────┐  │
│  │ Services Layer                               │  │
│  │ ├─ find_amenities()                          │  │
│  │ ├─ to_geojson()                              │  │
│  │ ├─ count_by_amenity()                        │  │
│  │ └─ count_by_canton()                         │  │
│  └──────────────────────────────────────────────┘  │
│           ↓ query                                   │
│  ┌──────────────────────────────────────────────┐  │
│  │ Extensions Layer                             │  │
│  │ └─ get_db() ──→ mongo_client[db_name]       │  │
│  └──────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────┘
                       │ PyMongo
                       ↓
┌──────────────────────────────────────────────────────┐
│  MongoDB                                             │
│  Database: osm                                       │
│  Collection: amenities (indexed, geospatial ready)  │
└──────────────────────────────────────────────────────┘
```

---

## Quick Reference: How to Add a Feature

### Example: Add a new amenity filter "by price range"

**Step 1: Update Models** (`models/amenity.py`)
```python
def build_amenity_doc(..., price_range=None):
    return {
        # existing fields...
        "price_range": price_range,  # e.g., "$$", "$$$"
    }
```

**Step 2: Update Service** (`services/amenity_service.py`)
```python
def find_amenities(db, bbox=None, amenity_type=None, price_range=None, limit=2000):
    query = {}
    # existing filters...
    if price_range:
        query["price_range"] = price_range
    return list(db.amenities.find(query).limit(limit))
```

**Step 3: Update Route** (`routes/amenities.py`)
```python
@amenities_bp.get("")
def list_amenities():
    # existing code...
    price_range = request.args.get("price_range")
    amenities = amenity_service.find_amenities(
        db, bbox=bbox, amenity_type=amenity_type, price_range=price_range
    )
    return jsonify(amenity_service.to_geojson(amenities))
```

**Step 4: Update Frontend** (`js/app.js`)
```javascript
// Add price range parameter to fetch
const params = new URLSearchParams();
params.append('price_range', selectedPrice);  // from UI dropdown
const response = await fetch(`/api/amenities?${params}`);
```

**Step 5: Create Index** (after data import)
```javascript
db.amenities.createIndex({ "price_range": 1 })
```

---

## Component Maturity

| Component | Status | Notes |
|-----------|--------|-------|
| Backend routes | ✅ Stable | Clean, RESTful, well-tested (in practice) |
| Services layer | ✅ Stable | Query/aggregation logic centralized |
| Database schema | ✅ Stable | GeoJSON Point, proper indexes |
| Frontend JS | ✅ Stable | Vanilla JS, no framework complexity |
| Data import pipeline | ✅ Stable | Three-stage ETL, idempotent, Docker ready |
| Configuration | ✅ Stable | Env-based, 12-factor compliant |
| Docker setup | ✅ Stable | Multi-stage, health checks, compose ready |

---

## Common Operations Reference

### Local Development
```bash
# Start dev stack with hot reload
docker compose up

# View logs
docker compose logs -f web

# Exec into running container
docker compose exec web bash
```

### Data Import
```bash
# Import Switzerland data
docker compose --profile import up data_import

# Import different country
GEOFABRIK_URL=https://...france.osm.pbf docker compose --profile import up data_import
```

### Database Inspection
```bash
# Connect to MongoDB
docker compose exec mongo mongosh -u admin -p changeme

# In mongosh shell:
use osm
db.amenities.countDocuments()
db.amenities.findOne()
db.amenities.getIndexes()
```

---

## Standards Implemented

✅ **Layered Architecture:** Routes → Services → DB  
✅ **Separation of Concerns:** Models, services, routes in distinct modules  
✅ **REST API:** Proper HTTP verbs, JSON, GeoJSON standard  
✅ **Database:** Geospatial indexes, aggregation pipelines, bulk ops  
✅ **Configuration:** Environment-based, no hardcoded secrets  
✅ **Container:** Multi-stage builds, health checks, Docker Compose  
✅ **ETL Pipeline:** Idempotent, three-stage (download, extract, load)  

⚠️ **Areas to Enhance (see standards_review.md):**
- Type hints
- Docstrings & comments
- Input validation
- Logging (vs. print)
- Test coverage
- API documentation
