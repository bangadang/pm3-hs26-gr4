The app's data snapshot, `amenities.geojson.gz`, is committed here: a GeoJSON FeatureCollection of the drinking-water points (main) and fallback amenities (bar, pub, cafe, restaurant, supermarket) in Switzerland, with a trimmed tag set.

Load it into MongoDB with `docker compose --profile seed run --rm seed`. Regenerate it with `python -m backend.data_import.fetch_osm` (see `docs/deployment/runbook.md`).

Other local exports (`*.json`) are not tracked by Git.
