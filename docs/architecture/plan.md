# Implementation plan

1. Install uv, run `uv sync`, then copy `.env.example` to `.env`.
2. Obtain a Switzerland-focused Overpass JSON export and place it under `data/`.
3. Run `uv run python -m backend.scripts.import_data data/osm-output.json`.
4. Start Flask with `uv run flask --app backend.server:create_app run --debug`.
5. Validate the map, API responses, and city chart.
6. Add geographic filtering and reliable canton boundary assignment.
7. Expand the importer and UI for toilets or other amenities.
