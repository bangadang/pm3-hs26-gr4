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

- `server/__init__.py`: Flask application factory, extension setup, blueprint registration, and teardown.
- `server/config.py`: environment-backed configuration.
- `server/routes.py`: HTTP input validation and response contracts.
- `server/services.py`: reusable query and business logic.
- `server/database.py`: MongoDB client lifecycle and database access.
- `scripts/import_data.py`: OSM parsing, normalization, and index creation.
- `templates/` and `static/`: browser presentation and client-side behavior.

Keep these responsibilities separate. Do not create database clients in routes or move business logic into templates or browser JavaScript.

## Data invariants

- Preserve OSM IDs.
- Store GeoJSON coordinates as `[longitude, latitude]`.
- Keep raw Overpass exports under `data/`; do not commit imported JSON files.
- Treat `addr:state` as provisional canton data; do not describe canton statistics as authoritative without spatial assignment.

## Development and validation

- Use Python 3.12 through uv.
- Run commands with `uv run`.
- Run focused tests first, then `uv run pytest` after Python, Flask, importer, or data changes.
- For frontend changes, perform a browser or manual smoke check of the affected page and API integration.
- Inspect `git diff` and `git status` before finishing.
- Preserve unrelated user changes. Do not overwrite the Claude and Gemini customization files unless the requested change targets them.
- Keep the Claude and Gemini project agents or skills synchronized only when intentionally updating both copies.
- Never run `git commit` yourself. The user wants to review changes and commit manually.
