# Data runbook: snapshot, local seed, Atlas

The app reads MongoDB only. Data comes from a committed snapshot, `data/amenities.geojson.gz`, produced by `backend/data_import/fetch_osm.py` and loaded by `backend/data_import/load_to_mongo.py`.

## Load local MongoDB (dev / demo)
1. `docker compose up -d` (dev) or `docker compose -f docker-compose.yml up -d` (demo).
2. `docker compose --profile seed run --rm seed`
3. Check `http://127.0.0.1:5000/api/stats/by-amenity`.

## Load Atlas (first time, and after a snapshot refresh)
1. Keep the Atlas URI in `backend/app/.env.local` (git-ignored), never in a committed file.
2. Check the target first (host and database name only, no password) and the current document count.
3. Back up before changing existing data: `mongodump --uri "<atlas uri>" --db osm --out backup-$(date +%F)`. Atlas M0 has no managed backups. The committed snapshot is the recovery path: re-running the loader rebuilds the collection.
4. Load: `uv run --project backend/app --env-file backend/app/.env.local python -m backend.data_import.load_to_mongo`
5. Verify: counts per category and amenity, `location_2dsphere` index present, storage well under the 512 MB M0 limit (the loader logs the size).

The loader upserts by (OSM type, id) and then deletes documents whose `load_id` differs from the current run, so re-running is safe and old data is removed.

## Refresh the snapshot
1. `uv run --project backend/app python -m backend.data_import.fetch_osm` (one Overpass request per canton and amenity type, about 180 in total).
2. Check the log: all 26 cantons, counts per type, file size.
3. Commit `data/amenities.geojson.gz`, then reload local and Atlas as above.

If Overpass answers with 504 or 500, the public servers are busy: wait and retry later. Do not loop.

## Notes
- M0 clusters pause after about 60 days of inactivity; resume the cluster in the Atlas UI if the site starts failing.
- Documents carry `schema_version` (currently 1) so future migrations can find old data.
