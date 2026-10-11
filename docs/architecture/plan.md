# Implementation plan

1. Install uv, run `uv sync`, then copy `.env.example` to `.env`.
2. Use the committed snapshot `data/amenities.geojson.gz` (refresh with `python -m backend.data_import.fetch_osm`).
3. Load it with `docker compose --profile seed run --rm seed`.
4. Start Flask with `uv run flask --app app:create_app run --debug`.
5. Validate the map, API responses, and city chart.
6. Add geographic filtering and reliable canton boundary assignment.
7. Expand the importer and UI for toilets or other amenities.
