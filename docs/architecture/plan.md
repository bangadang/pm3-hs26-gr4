# Implementation plan

1. Install uv and sync the dependency project with `uv sync --project backend/app`.
2. Obtain an Overpass JSON export containing an `elements` array and place it under `data/`.
3. Start MongoDB and run `uv run python -m backend.scripts.import_data data/osm-output.json`.
4. Start the Flask application with `uv run --project backend/app flask --app backend.app:create_app run --debug`.
5. Validate `/`, `/health`, `/api/amenities`, `/api/amenities/types`, `/api/stats/by-amenity`, `/api/stats/by-canton`, and the browser map/chart.
6. Add geographic filtering and reliable canton boundary assignment.
7. Expand the importer or UI for additional amenities (e.g. `amenity=toilets`).
