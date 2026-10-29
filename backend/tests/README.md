# Backend tests

60 tests: unit tests plus integration tests that use [testcontainers](https://testcontainers-python.readthedocs.io/)
to start an ephemeral MongoDB container (`mongo:7.0.14`). Docker must be reachable for the integration tests.

## Run

```bash
uv run --project backend/app pytest
```

CI (`.github/workflows/ci.yml`, job `test`) runs the same command on every pull request and on `main`.

## What is covered

| File | Covers |
|---|---|
| `test_routes.py` | API contract against a real MongoDB: `/health` (200 and 503), `/` and the elements the frontend scripts need, amenity filters (`type`, `bbox`, pagination), stats endpoints, parameter validation (400s), JSON `404`/`500` |
| `test_nearest.py` | `GET /api/nearest`: ordering, radius, `main` -> `fallback`, limit of 10, input validation (400s), `parse_nearest_args` |
| `test_amenity_service.py` | `to_geojson` (including hidden internal fields), query and aggregation helpers |
| `test_app_factory.py` | `create_app`, e.g. refusing to start without `SECRET_KEY` |
| `test_amenity_types.py` | `classify()` and tag whitelist (main and fallback types, `shop=supermarket`) |
| `test_fetch_osm.py` | Overpass element -> GeoJSON feature (nodes, ways with `center`), query building; no network access |
| `test_load_to_mongo.py` | Loader: feature mapping, gzip input, indexes, idempotent re-load, pruning of stale documents |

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
