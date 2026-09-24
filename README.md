# OSM Drinking Water Finder Switzerland

A Flask, MongoDB, Leaflet, and Chart.js application for discovering OSM drinking-water points in Switzerland.

## Setup

Install [uv](https://docs.astral.sh/uv/), then run:

```powershell
uv sync
Copy-Item .env.example .env
```

The project requires Python 3.12, declared in `.python-version` and `pyproject.toml`. Start MongoDB, import an Overpass JSON export, then run:

```powershell
uv run python -m backend.scripts.import_data data/osm-output.json
uv run flask --app backend.server:create_app run --debug
```

Open `http://127.0.0.1:5000`. See [docs/architecture.md](docs/architecture.md) and [docs/plan.md](docs/plan.md) for the data model and next steps.

## Tests

```powershell
uv run pytest
```

## Project layout

- `backend/` contains the Flask application, MongoDB integration, importer, and backend tests.
- `frontend/` contains the Jinja templates and browser assets served by Flask.
- `data/` contains raw OSM input files and import documentation.