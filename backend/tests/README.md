# Backend tests

147 tests: unit tests plus integration tests that use [testcontainers](https://testcontainers-python.readthedocs.io/)
to start an ephemeral MongoDB container (`mongo:7.0.14`). Docker must be reachable for the integration tests.

## Run

```bash
uv run --project backend/app pytest
```

CI (`.github/workflows/ci.yml`, job `test`) runs the same command on every pull request and on `main`.

## What is covered

| File | Covers |
|---|---|
| `test_routes.py` | API contract against a real MongoDB: `/health` (200 and 503), `/` and `/statistik` with the elements the scripts need, skip link and navigation, amenity filters (`type`, `category`, `bbox`, pagination), all stats endpoints (`group_by=canton`, `meta`, `completeness`, `by-municipality`, `municipalities-without-water`, ...), parameter validation (400s), JSON `404`/`500` |
| `test_nearest.py` | `GET /api/nearest`: ordering, radius, `main` -> `fallback`, `category` (`main`, `fallback`, `all`), `filter` per category, never suggesting undrinkable or private points, limit of 10, input validation (400s), `parse_nearest_args` |
| `test_amenity_service.py` | `find_amenities` filters, `to_geojson` (including hidden internal fields), aggregation helpers, canton area and population tables |
| `test_tag_values.py` | Value classes per tag (`classify`), `tag_value_classes` (classes, other, missing), `data_quality` |
| `test_app_factory.py` | `create_app`, e.g. refusing to start without `SECRET_KEY` |
| `test_amenity_types.py` | `classify()` and tag whitelist (main and fallback types, `shop=supermarket`) |
| `test_fetch_osm.py` | Overpass element -> GeoJSON feature (nodes, ways with `center`), query building, OSM date and fetch time in the snapshot metadata, old cache files; no network access |
| `test_municipalities.py` | Boundary relations -> polygons (joined outer ways, inner rings cut out), point -> municipality, foreign municipalities without BFS number skipped, canton from an inner point |
| `test_load_to_mongo.py` | Loader: feature mapping, coordinate and Switzerland checks, gzip input, indexes, idempotent re-load, pruning of stale documents, `municipalities` collection, `meta` dates |

Shared fixtures are in `conftest.py` (`mongo_container`, `app`, `client`, `db`, `seed_amenities`); sample data is in `fixtures/sample_amenities.geojson`. The frontend has no tests yet.

## First-run speedup

Enable container reuse so the MongoDB container stays alive between `pytest`
invocations (one slow boot, then instant reuses):

```bash
echo "testcontainers.reuse.enable=true" >> ~/.testcontainers.properties
```

## WSL / Docker Desktop

If the fixture skips with "Docker not reachable", enable Docker Desktop's WSL
integration (Settings -> Resources -> WSL Integration), then reopen your shell.
If you use rootless or custom Docker, export `DOCKER_HOST`:

```bash
export DOCKER_HOST=unix:///var/run/docker.sock
```

## Running only fast tests

Tests that require Docker/MongoDB are marked `@pytest.mark.integration`. To
skip them:

```bash
uv run --project backend/app pytest -m "not integration"
```
