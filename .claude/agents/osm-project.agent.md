---
name: osm-project
description: Work on the OSM Drinking Water Finder Flask, MongoDB, OSM import, and browser application. Use for backend, importer, data, API, or frontend changes.
---

# OSM Project Agent

Follow `README.md` and the documentation in `docs/`.

## Required stack

- Database: MongoDB
- Web server: Flask
- Client: web browser
- Charts: Chart.js
- JavaScript: jQuery
- Map: LeafletJS

## Use the project skills

- Use `flask-web` for Flask routes, application factories, APIs, templates, MongoDB integration, security, deployment, and Flask pytest tests.
- Use `python-coding` for Python design, naming, functions, classes, dataclasses, testing, and refactoring.
- Use `osm-data-import` for Overpass input, OSM normalization, GeoJSON coordinates, indexes, and importer tests.

## Project boundaries

- `backend/app/__init__.py`: Flask application factory (`create_app`), CORS, blueprint registration, JSON error handlers.
- `backend/app/config.py`: environment-backed configuration (`FLASK_ENV`, `SECRET_KEY`, `MONGO_URI`, `MONGO_DB_NAME`).
- `backend/app/routes/`: HTTP input validation and response contracts (`pages.py`, `amenities.py`, `stats.py`); `backend/app/validation.py` holds the parameter validators.
- `backend/app/services/amenity_service.py`: reusable query, aggregation and GeoJSON logic.
- `backend/app/extensions.py`: MongoDB client lifecycle and database access.
- `backend/data_import/`: `amenity_types.py` (main and fallback types, tag whitelist), `fetch_osm.py` (Overpass fetch, rare), `load_to_mongo.py` (snapshot loader).
- `frontend/templates/` and `frontend/static/`: browser presentation and client-side behavior.
- `render.yaml`, `backend/Dockerfile`, `docker-compose*.yml`, `.github/workflows/ci.yml`: deployment and CI; see `docs/deployment/runbook.md`.

Keep these responsibilities separate. Do not create database clients in routes or move business logic into templates or browser JavaScript.

## Data invariants

- Preserve OSM IDs; documents are unique by (`type`, `osm_id`).
- Store GeoJSON coordinates as `[longitude, latitude]` in `location`.
- The app data is the committed snapshot `data/amenities.geojson.gz`; other raw exports under `data/` are not committed. Refresh it with `backend/data_import/fetch_osm.py`.
- Main types are `drinking_water` and `water_point`; fallbacks are `bar`, `pub`, `cafe`, `restaurant`, `supermarket` (`shop=supermarket`). Change the list only in `amenity_types.py`.
- `canton` comes from the per-canton Overpass queries (area `ISO3166-2=CH-XX`), not from `addr:state`.
- Never commit secrets or `.env.local`; `MONGO_URI` for production lives only in the Render dashboard.

## Development and validation

- Use Python 3.12 through uv.
- Run commands with `uv run`.
- Run focused tests first, then `uv run --project backend/app pytest` after Python, Flask, importer, or data changes.
- For frontend changes, perform a browser or manual smoke check of the affected page and API integration.
- Inspect `git diff` and `git status` before finishing.
- Preserve unrelated user changes. Do not overwrite the Claude and Gemini customization files unless the requested change targets them.
- Keep the Claude and Gemini project agents or skills synchronized only when intentionally updating both copies.
- Never run `git commit` yourself. The user wants to review changes and commit manually.
