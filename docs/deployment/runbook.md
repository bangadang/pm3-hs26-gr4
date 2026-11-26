# Operations runbook: data, Atlas, Render

The app reads MongoDB only. Data comes from a committed snapshot, `data/amenities.geojson.gz`, produced by `backend/data_import/fetch_osm.py` and loaded by `backend/data_import/load_to_mongo.py`.

## Environments

| | Dev | Local demo | Production |
|---|---|---|---|
| Start | `docker compose up` | `docker compose -f docker-compose.yml up --build` | merge to `main` |
| Server | `flask run --debug` | gunicorn | gunicorn on `$PORT` |
| Database | `mongo` container | `mongo` container | MongoDB Atlas (M0), database `osm` |

## Load local MongoDB (dev / demo)
1. Start a stack (see above).
2. `docker compose --profile seed run --rm seed`
3. Check `http://127.0.0.1:5000/api/stats/by-amenity`.

## MongoDB Atlas
- **Database user:** a dedicated user with `readWrite` on the project's data; the connection string is `mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?appName=...` (URL-encode special characters in the password). The database name is not part of the URI; it comes from `MONGO_DB_NAME` (`osm`).
- **Network Access / IP Access List:** add Render's outbound ranges for the service's region (Render dashboard -> service -> Connect -> Outbound; currently `74.220.51.0/24` and `74.220.59.0/24` for Frankfurt) and the IP of every machine that loads data (Atlas has an "Add Current IP Address" button). A service that cannot reach Atlas shows `SSL handshake failed ... TLSV1_ALERT_INTERNAL_ERROR` in the Render log and `/health` stays failing.
- **Initial load (done):** `MONGO_DB_NAME=osm uv run --project backend/app --env-file backend/app/.env.local python -m backend.data_import.load_to_mongo data/amenities.geojson.gz` created the database `osm`, the collection `amenities`, its indexes and 45,035 documents (about 2.7 MB).
- **Local secrets:** keep the Atlas URI in `backend/app/.env.local` (git-ignored), never in a committed file.

## Load or refresh Atlas
1. Check the target first (host and database name only, no password) and the current document count.
2. Back up before changing existing data: `mongodump --uri "<atlas uri>" --db osm --out backup-$(date +%F)`. Atlas M0 has no managed backups; the committed snapshot is the recovery path, because re-running the loader rebuilds the collection.
3. Load: `MONGO_DB_NAME=osm uv run --project backend/app --env-file backend/app/.env.local python -m backend.data_import.load_to_mongo`
4. Verify: counts per category and amenity, the indexes (`location_2dsphere`, `amenity_1`, `category_1`, `canton_1_amenity_1`, `municipality_1_amenity_1`, `municipality_bfs_1_category_1`, `type_1_osm_id_1`), the `municipalities` collection (2,114 documents for the 2026 snapshot), the `meta` document (`db.meta.find_one({"_id": "amenities"})` has `fetched_at` and `loaded_at`), storage far below the 512 MB limit (the loader logs it), then `/api/stats/by-amenity` on the live site.

The loader upserts by (OSM type, id) and then deletes documents whose `load_id` differs from the current run, so re-running is safe and removed OSM objects disappear.

## Refresh the snapshot
1. `uv run --project backend/app python -m backend.data_import.fetch_osm` (one request per canton and amenity type plus one per canton for the municipality boundaries and one for the canton boundaries, 209 in total; finished ones are cached in `data/.fetch_cache/`, so run it again after a failure).
2. Check the log: all 26 cantons, counts per type, file size. The snapshot is only written when every query succeeded.
3. Commit `data/amenities.geojson.gz` in a PR, then reload local and Atlas as above.

The script uses `overpass.osm.ch` first and `overpass-api.de` as fallback (`OVERPASS_URL` overrides, comma-separated). If servers answer 500 or 504 they are busy: wait and retry later; do not loop.

## Deployment (Render)
- `render.yaml` defines the web service (`osm-drinking-water`, Docker, free plan, Frankfurt, health check `/health`, `autoDeployTrigger: checksPass`).
- **First setup:** Render dashboard -> New -> Blueprint -> select the repository and `main`; enter `MONGO_URI` when prompted (`sync: false`, so it is never in git). `SECRET_KEY` is generated, `MONGO_DB_NAME` is `osm`.
- **Change a secret:** service -> Environment -> edit `MONGO_URI` -> save (redeploys).
- **Deploy:** automatic after a merge to `main` once the CI checks pass.
- **Roll back:** service -> Deploys -> choose an earlier successful deploy -> Rollback/redeploy; check `/health` afterwards.
- **Free tier:** the service sleeps when idle (the first request can take about a minute).

## Branch protection (GitHub)
`main` requires a pull request and the `test` and `docker` status checks, requires branches to be up to date, and blocks force pushes and deletion. Administrators can bypass in an emergency; do not use that routinely.

## Notes
- Atlas M0 clusters pause after a long period of inactivity (about 60 days); resume the cluster in the Atlas UI if the site starts failing.
- Documents carry `schema_version` (currently 1) so future migrations can find old data.
