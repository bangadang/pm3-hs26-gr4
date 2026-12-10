---
name: osm-data-import
description: Fetch, validate, and load OpenStreetMap amenity data (drinking water and fallbacks) for this project.
---

# OSM Data Import

Use this skill when changing the amenity types, the Overpass fetch, the snapshot format, the loader, or the indexes.

1. The data flow is: `backend/data_import/fetch_osm.py` (Overpass, one query per canton and type plus the municipality and canton boundaries) -> `municipalities.py` (point -> municipality, shapely) -> `data/amenities.geojson.gz` (GeoJSON `FeatureCollection` with a top-level `metadata` member: `osm_base`, `fetched_at`, `municipalities`; committed) -> `backend/data_import/load_to_mongo.py` (collections `amenities`, `municipalities`, `meta`; local MongoDB or Atlas).
2. Change which types are loaded only in `backend/data_import/amenity_types.py` (`MAIN_TYPES`, `FALLBACK_TYPES`, `classify()`, `TAG_WHITELIST`); the fetch script and loader both use it.
3. Preserve OSM IDs and GeoJSON `[longitude, latitude]` order. Documents are unique by (`type`, `osm_id`); keep `category`, `canton`, `municipality`, `municipality_bfs`, `schema_version` and `load_id` consistent with `docs/components.md`.
4. The loader must stay idempotent: upsert by (`type`, `osm_id`), then prune documents with a different `load_id`; the same for `municipalities` (by BFS number), and a snapshot without a municipality list must not wipe that collection. It must work for both a local MongoDB and Atlas through `MONGO_URI` / `MONGO_DB_NAME`.
5. Be gentle with Overpass: small queries, a descriptive `User-Agent`, backoff on 429/5xx, no retry loops. `data/.fetch_cache/` makes an interrupted fetch resumable.
6. Update the tests (`backend/tests/test_amenity_types.py`, `test_fetch_osm.py`, `test_municipalities.py`, `test_load_to_mongo.py`, fixture `fixtures/sample_amenities.geojson`) and run `uv run --project backend/app pytest`.
7. Never write to the production Atlas database without the user's explicit go-ahead; follow `docs/deployment/runbook.md`.
