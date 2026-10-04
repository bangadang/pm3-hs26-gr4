# OSM Drinking Water Finder Switzerland

A Flask, MongoDB, Leaflet, and Chart.js application for discovering OSM drinking-water points in Switzerland.

## Setup

Install [uv](https://docs.astral.sh/uv/), then run:

```powershell
uv sync --project backend/app
```

Copy `.env.example` to `.env.local` and generate your own values for `SECRET_KEY` and `MONGO_INITDB_ROOT_PASSWORD` — see the comments in `.env.example` for the one-liner. Each dev runs their own local MongoDB, so there is no shared secret to coordinate; just make up your own. `.env.local` is gitignored, and `docker compose up` refuses to start without these set.

The dependency project is declared in `backend/app/pyproject.toml` and requires Python 3.12. Start MongoDB, then import an Overpass JSON export and run the tested Flask application:

```powershell
uv run python -m backend.scripts.import_data data/osm-output.json
uv run --project backend/app flask --app backend.app:create_app run --debug
```

Open `http://127.0.0.1:5000`. See [docs/architecture/architecture.md](docs/architecture/architecture.md) and [docs/architecture/plan.md](docs/architecture/plan.md) for the current design and next steps.

## Tests

```powershell
$env:PYTHONPATH = "."
uv run --project backend/app pytest
```

## Docker Operations

### Start the application stack

Start MongoDB and Flask web server with automatic code reloading for development:

```bash
docker compose up
```

Access the app at `http://127.0.0.1:5000`.

### Production build and run

Build and run the production runtime image:

```bash
docker compose -f docker-compose.yml build
docker compose -f docker-compose.yml up
```

The production build uses a slim Python base image with only runtime dependencies. Port 5000 is bound to `127.0.0.1` for security.

### Import OSM data

Import OpenStreetMap data into MongoDB (runs the data import pipeline):

```bash
docker compose --profile import up data_import
```

The data import service will:
1. Download OSM data from Geofabrik (configurable via `GEOFABRIK_URL`)
2. Extract amenities using the osmium library
3. Load results into MongoDB

Set the download URL via environment variable:

```bash
GEOFABRIK_URL=https://download.geofabrik.de/europe/france-latest.osm.pbf docker compose --profile import up data_import
```

### Stop all services

```bash
docker compose down
```

Remove volumes (including MongoDB data):

```bash
docker compose down -v
```

### View logs

View logs from all services:

```bash
docker compose logs -f
```

View logs from a specific service:

```bash
docker compose logs -f web
docker compose logs -f mongo
```

### Health checks

The web and mongo services include health checks. View container health:

```bash
docker compose ps
```

Healthy containers show status `(healthy)`. Health information is also available via:

```bash
docker inspect <container_id> --format='{{.State.Health.Status}}'
```

### Rebuild images

Force rebuild of all images:

```bash
docker compose build --no-cache
```

Rebuild a specific service:

```bash
docker compose build --no-cache web
```

### Environment configuration

Configure services via environment variables in `.env` or on the command line:

```bash
MONGO_INITDB_ROOT_USERNAME=admin MONGO_INITDB_ROOT_PASSWORD=secure docker compose up
```

Common variables:
- `MONGO_INITDB_ROOT_USERNAME`: MongoDB root user (default: `admin`)
- `MONGO_INITDB_ROOT_PASSWORD`: MongoDB root password (default: `changeme`)
- `MONGO_URI`: MongoDB connection string (default: `mongodb://mongo:27017/osm`)
- `MONGO_DB_NAME`: Database name (default: `osm`)
- `GEOFABRIK_URL`: URL for OSM data download (default: Switzerland latest)
- `FLASK_ENV`: Flask environment (default: `production`; `development` in override)
- `SECRET_KEY`: Flask secret key for sessions (default: `change-this-secret-key`)

## Deployment

Production runs on Render.com with MongoDB Atlas; `main` auto-deploys.

- **Setup / plan**: [docs/deployment/plan.md](docs/deployment/plan.md)
- **Operations cheatsheet**: [docs/deployment/runbook.md](docs/deployment/runbook.md)
- **Infrastructure config**: [`render.yaml`](render.yaml) at the repo root
- **Live URL**: `https://osm-drinking-water-xxxx.onrender.com` *(fill in after first deploy)*

## Project layout

- `backend/` contains the Flask application, MongoDB integration, importer, and backend tests.
- `backend/app/` is the Flask package (app factory, blueprints, services) used by both the test suite and the Docker web image. Its uv project files (`pyproject.toml`, `uv.lock`) live here.
- `backend/scripts/import_data.py` is the active local Overpass JSON importer.
- `backend/tests/` holds the pytest + testcontainers integration suite (see `backend/tests/README.md`).
- `frontend/` contains the Jinja templates and browser assets served by Flask.
- `data/` contains raw OSM input files and import documentation.