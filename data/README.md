The app's data snapshot, `amenities.geojson.gz`, is committed here: a GeoJSON FeatureCollection of the drinking-water points (main) and fallback amenities (bar, pub, cafe, restaurant, supermarket) in Switzerland, with a trimmed tag set.

Snapshots written by the current `fetch_osm` carry a top-level `"metadata"` member with two dates: `osm_base`, the OSM data date reported by Overpass (only overpass-api.de reports a real date; overpass.osm.ch sends a replication sequence number, which is dropped), and `fetched_at`, when the queries ran. Both are the oldest value across all queries. The loader copies them, together with the load time, into the `meta` collection; `/statistik` shows the most precise one as "Datenstand".

Each feature also carries `municipality` and `municipality_bfs`: name and BFS number of the Swiss municipality (OSM admin_level=8 with `swisstopo:BFS_NUMMER`) whose boundary contains the point. `metadata.municipalities` lists all Swiss municipalities as `{bfs, name, canton}`; the canton is the one (admin_level=4) containing an inner point of the municipality. The loader writes this list into the `municipalities` collection, used for "Gemeinden ohne Trinkwasserstelle" on `/statistik`. The boundaries themselves are only kept in the untracked fetch cache.

Load it into MongoDB with `docker compose --profile seed run --rm seed`. Regenerate it with `python -m backend.data_import.fetch_osm` (see `docs/deployment/runbook.md`).

Other local exports (`*.json`) are not tracked by Git.
