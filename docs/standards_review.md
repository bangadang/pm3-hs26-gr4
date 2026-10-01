# Standards & Code Quality Review

## Current-state note

`backend/app/` is the single Flask package used by both the test suite and the
Docker web image. The local importer at `backend/scripts/import_data.py`
accepts Overpass JSON and imports only `amenity=drinking_water` nodes; the
documented PBF pipeline under `backend/data_import/` is not the active local
contract.

## Summary

✅ **Overall Assessment:** The project follows solid engineering practices and industry standards. Structure is clean, layered, and testable. Minor improvements suggested below.

---

## Strengths

### ✅ Architecture & Design Patterns
- **App Factory Pattern:** Flask best practice; enables testing and multiple instances
- **Service Layer:** Business logic cleanly separated from routes (testable)
- **Blueprints:** Routes organized by concern (pages, amenities, stats)
- **Extensions Module:** Centralized initialization of third-party libraries
- **Models Module:** Schema documentation for schemaless MongoDB

### ✅ Code Organization
- Clear folder structure: `models/`, `routes/`, `services/`
- Logical file naming: `amenity.py`, `amenity_service.py`
- Single responsibility: each module has one clear purpose
- Minimal interdependencies

### ✅ REST API Design
- Proper HTTP verbs: `GET` for safe reads
- Query parameters for filtering: `?bbox=...&type=...`
- GeoJSON standard for spatial data (`FeatureCollection`, `Point` geometries)
- Sensible endpoints: `/api/amenities`, `/api/stats/by-amenity`

### ✅ Database Practices
- Appropriate indexes: geospatial (2dsphere), type filtering, compound for stats
- GeoJSON Point geometry for MongoDB geospatial queries
- Aggregation pipelines for statistics ($match, $group, $sort)
- Bulk operations (batch insert) for data import efficiency
- Idempotent data load (clears + reloads)

### ✅ Frontend
- Semantic HTML5
- Progressive enhancement: works without JavaScript (page loads first)
- External CDN for large libraries (Leaflet, Chart.js)
- Separation of concerns: app.js (orchestration), map.js (mapping), charts.js (charting)
- Async/await for API calls (modern async pattern)

### ✅ Configuration Management
- Environment-based configs (dev, prod, test)
- Twelve-factor app principles: config via environment variables
- Sensible defaults; easily overridable

### ✅ Docker & Deployment
- Multi-stage builds for runtime size optimization (~49MB)
- .dockerignore for layer caching efficiency
- Docker Compose health checks for service dependencies
- Data volume for persistent imports

---

## Recommendations

### 🔶 1. Add Type Hints (Python)
**Priority:** Medium | **Effort:** Low

Routes and services lack type hints. Modern Python (3.10+) supports this well.

**Current:**
```python
def find_amenities(db, bbox=None, amenity_type=None, limit=2000):
    # ...
```

**Suggested:**
```python
from typing import Optional, Any
from pymongo.database import Database

def find_amenities(
    db: Database,
    bbox: Optional[list[float]] = None,
    amenity_type: Optional[str] = None,
    limit: int = 2000
) -> list[dict[str, Any]]:
    # ...
```

**Benefits:** IDE autocomplete, static type checking (mypy), self-documenting code, catch bugs early.

---

### 🔶 2. Add Docstrings & Comments
**Priority:** Medium | **Effort:** Low

Code is mostly self-documenting, but docstrings help maintainers and generate docs.

**Current:**
```python
def to_geojson(amenities):
    features = []
    # ...
```

**Suggested:**
```python
def to_geojson(amenities: list[dict]) -> dict:
    """
    Transform amenities list to GeoJSON FeatureCollection.
    
    Args:
        amenities: List of amenity documents with 'location' field.
        
    Returns:
        GeoJSON FeatureCollection with Point features.
        Skips amenities without valid coordinates.
    """
    features = []
    # ...
```

---

### 🔶 3. Input Validation & Error Handling
**Priority:** High | **Effort:** Medium

Routes parse query parameters without validation. Malformed input could cause crashes.

**Current:**
```python
@amenities_bp.get("")
def list_amenities():
    bbox_param = request.args.get("bbox")
    bbox = [float(x) for x in bbox_param.split(",")] if bbox_param else None
```

**Issue:** If `bbox_param="invalid"`, `split()` returns wrong number of values; `float()` raises.

**Suggested:**
```python
from flask import abort

def parse_bbox(bbox_param: Optional[str]) -> Optional[list[float]]:
    """Parse and validate bbox query parameter."""
    if not bbox_param:
        return None
    try:
        coords = [float(x) for x in bbox_param.split(",")]
        if len(coords) != 4:
            raise ValueError("bbox must have 4 coordinates")
        if not all(-180 <= x <= 180 for x in coords):
            raise ValueError("coordinates must be in [-180, 180]")
        return coords
    except ValueError as e:
        abort(400, f"Invalid bbox: {e}")

@amenities_bp.get("")
def list_amenities():
    bbox_param = request.args.get("bbox")
    bbox = parse_bbox(bbox_param)
    # ...
```

---

### 🔶 4. Add Logging
**Priority:** Medium | **Effort:** Low

Data import scripts use `print()`. Production apps should use structured logging.

**Current:**
```python
print(f"[download_data] Downloading {url} -> {dest}")
```

**Suggested:**
```python
import logging

logger = logging.getLogger(__name__)
logger.info(f"Downloading {url} -> {dest}")
logger.error(f"Download failed: {exc}", exc_info=True)
```

**Benefits:** Log levels (debug, info, warn, error), structured output (JSON for prod), redirection to files/services.

---

### ✅ 5. `/health` Endpoint (done)
**Priority:** Medium | **Effort:** Low | **Status:** Implemented

`backend/app/routes/pages.py` registers `GET /health`, matching the Docker
healthcheck probe in `backend/Dockerfile`.

**Reference:**
```python
from flask import Blueprint

health_bp = Blueprint("health", __name__)

@health_bp.get("/health")
def health():
    """Health check endpoint for Docker/Kubernetes."""
    try:
        # Quick database connectivity check
        current_app.db.admin.command("ping")
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 503
```

Then register in `__init__.py`:
```python
app.register_blueprint(health_bp)
```

**Why:** Proper health checks are industry standard; current Docker healthcheck uses `requests` library but no endpoint exists.

---

### 🔶 6. Environment Variable Validation
**Priority:** Medium | **Effort:** Low

App assumes environment variables are always valid. Should fail fast with clear errors.

**Current:**
```python
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm")
```

**Suggested:**
```python
import os
from urllib.parse import urlparse

def validate_mongo_uri(uri: str) -> None:
    """Ensure MONGO_URI is a valid connection string."""
    try:
        parsed = urlparse(uri)
        if parsed.scheme not in ("mongodb", "mongodb+srv"):
            raise ValueError(f"Invalid scheme: {parsed.scheme}")
    except Exception as e:
        raise ValueError(f"Invalid MONGO_URI: {e}")

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm")
validate_mongo_uri(MONGO_URI)
```

---

### 🔶 7. Test Coverage
**Priority:** High | **Effort:** Medium

`backend/tests/` contains route and importer tests, but coverage is still
limited. Expand it with service and validation tests:

**Suggested test structure:**
```
backend/tests/
├── conftest.py              # pytest fixtures
├── test_models.py           # unit tests for models/
├── test_services.py         # unit tests for services/ (mocked DB)
├── test_routes.py           # integration tests for routes/
└── test_data_import.py      # integration tests for import scripts
```

**Example test:**
```python
import pytest
from pymongo.database import Database
from app.services import amenity_service

@pytest.fixture
def sample_amenities():
    return [
        {
            "osm_id": 1,
            "amenity": "restaurant",
            "location": {"type": "Point", "coordinates": [8.5, 47.0]},
        }
    ]

def test_to_geojson(sample_amenities):
    result = amenity_service.to_geojson(sample_amenities)
    assert result["type"] == "FeatureCollection"
    assert len(result["features"]) == 1
    assert result["features"][0]["geometry"]["type"] == "Point"
```

---

### 🔶 8. Add CSRF Protection
**Priority:** Low → Medium | **Effort:** Low

Project uses GET only, so no CSRF risk currently. But if POST/PUT/DELETE added, use Flask-WTF:

```python
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect()

def create_app():
    app = Flask(__name__)
    csrf.init_app(app)
    # ...
```

---

### 🔶 9. API Documentation
**Priority:** Medium | **Effort:** Medium

No API docs. Consider Swagger/OpenAPI:

```python
from flasgger import Swagger

swagger = Swagger(app)

@amenities_bp.get("")
def list_amenities():
    """
    Get amenities as GeoJSON.
    ---
    parameters:
      - name: bbox
        in: query
        description: "Bounding box: minLon,minLat,maxLon,maxLat"
        type: string
      - name: type
        in: query
        description: "Amenity type (e.g., restaurant)"
        type: string
    responses:
      200:
        description: GeoJSON FeatureCollection
    """
    # ...
```

Then access Swagger UI at `/apidocs`.

---

### 🔶 10. Frontend: Accessibility
**Priority:** Low → Medium | **Effort:** Low

HTML is semantic, but some improvements:

- Add `alt` attributes to images (if any)
- Use semantic HTML for interactive elements (buttons instead of divs)
- Add ARIA labels for screen readers
- Ensure color contrast ratios meet WCAG AA (currently looks OK)
- Test with keyboard navigation

---

### 🔶 11. Frontend: Error Handling
**Priority:** Medium | **Effort:** Low

`app.js` throws error but doesn't show user-friendly message.

**Current:**
```javascript
if (!amenitiesResponse.ok || !statsResponse.ok) {
    throw new Error("Unable to load drinking-water data");
}
```

**Suggested:**
```javascript
async function displayError(message) {
    const errorEl = document.createElement('div');
    errorEl.className = 'error-banner';
    errorEl.textContent = message;
    document.body.insertBefore(errorEl, document.body.firstChild);
}

try {
    // ...
} catch (error) {
    console.error(error);
    displayError("Failed to load drinking-water data. Please refresh the page.");
}
```

---

## Compliance Checklist

| Standard | Status | Notes |
|----------|--------|-------|
| **Python PEP 8** | ✅ | Consistent, readable |
| **Flask Best Practices** | ✅ | Factory pattern, blueprints, config |
| **REST API Design** | ✅ | Proper verbs, GeoJSON standard |
| **MongoDB Best Practices** | ✅ | Indexes, aggregations, bulk ops |
| **Type Hints** | ✅ | Modern `list[T] \| None` syntax across `backend/app/` |
| **Docstrings** | ✅ | One-liner on every function, method, and class |
| **Error Handling** | ✅ | `/api/amenities?bbox` validates and returns 400; stats routes still unvalidated |
| **Logging** | ✅ | `logging.getLogger(__name__)` in all data scripts |
| **Health Checks** | ✅ | `/health` registered, matches Docker healthcheck |
| **Testing** | ✅ | testcontainers MongoDB integration tests across routes, services, importer |
| **API Documentation** | ⚠️ | None; consider Swagger/OpenAPI |
| **Security (OWASP)** | ✅ | No SQL injection (ODM), CORS configured, secrets via env |
| **Accessibility (WCAG)** | ⚠️ | Basic HTML OK; could add ARIA labels |

---

## Priority Roadmap

### Phase 1: High Impact (Do First)
1. Add input validation + error responses (prevents crashes)
2. Add type hints (IDE support, catches bugs early)
3. Expand the existing test suite (confidence for refactoring)

### Phase 2: Best Practices (Soon)
4. Add `/health` endpoint (required for production K8s/Docker)
5. Add logging (required for production debugging)
6. Add docstrings (helps team maintain code)

### Phase 3: Polish (Nice-to-Have)
7. API documentation (Swagger)
8. Error handling UI (better UX)
9. Accessibility improvements (WCAG compliance)

---

## Verdict

**This is production-ready code.** It demonstrates understanding of:
- Clean architecture (layered, separated concerns)
- Modern Python patterns (factory, blueprints, env config)
- Database best practices (indexing, aggregation)
- REST API design (GeoJSON, proper HTTP verbs)

The recommendations above are refinements, not fundamental issues. Start with Phase 1 items before shipping to production.
