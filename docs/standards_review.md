# Standards & Code Quality Review

Status of the original review findings, re-checked against `main`. The first review (before the backend consolidation, the test suite and the deployment work) listed eleven recommendations; most are now done.

## Summary

| # | Recommendation | Status | Evidence |
|---|----------------|--------|----------|
| 1 | Type hints | Mostly done | Annotations on routes, services, validation, extensions and `backend/data_import/*`. Missing on `create_app`, `get_config` and the nested error handlers in `backend/app/__init__.py` / `config.py`. No type checker runs in CI. |
| 2 | Docstrings and comments | Done | Every public function in `backend/app` and `backend/data_import` has a docstring. |
| 3 | Input validation and error handling (backend) | Done | `bbox` (four numbers), `limit` (1-5000), `skip` (>= 0), `type`/`canton` allow-list (`validation.py`); `400` with `{"error"}`; JSON `404` and `500` handlers in `create_app`. Covered by `backend/tests/test_routes.py`. |
| 4 | Logging | Partly done | The loader and fetch script use `logging`; the app logs unhandled exceptions and failed health checks through `app.logger`. No request logging and no central log configuration. |
| 5 | `/health` endpoint | Done | `routes/pages.py::health` pings MongoDB (200 / 503). Used by the container healthchecks and by Render (`healthCheckPath`). |
| 6 | Environment variable validation | Partly done | `create_app` raises when `SECRET_KEY` is missing; `docker-compose.yml` has defaults for local use only. `MONGO_URI` is not validated at startup (an unreachable database shows up in `/health`). |
| 7 | Test coverage | Done (no coverage metric) | 59 tests: unit tests plus integration tests against a MongoDB testcontainer (`backend/tests/`), run by CI. Coverage is not measured; the frontend has no tests. |
| 8 | CSRF protection | Not applicable | The API is read-only (GET) and the app has no forms, sessions or authentication. Revisit if write endpoints are added. |
| 9 | API documentation | Open | Routes and parameters are documented in `docs/components.md`; there is no OpenAPI/Swagger description. |
| 10 | Frontend accessibility | Partly done | `<html lang="en">` and an `aria-label` on the map section. No keyboard or screen-reader handling for markers, no text alternative for the chart. |
| 11 | Frontend error handling | Open | `app.js` throws on a failed response and shows nothing to the user. Worse, the frontend currently calls an endpoint that does not exist (see below). |

## Compliance checklist

| Standard | Status | Notes |
|----------|--------|-------|
| Flask structure | Yes | App factory, blueprints, services, config classes |
| REST / GeoJSON | Yes | GET-only JSON API; `FeatureCollection` of Point features with `[lon, lat]` order |
| MongoDB practices | Yes | 2dsphere, compound and unique indexes; idempotent upserts; aggregations |
| Secrets | Yes | Only via environment variables; `.env`, `.env.local` git-ignored; Render generates `SECRET_KEY`; `MONGO_URI` only in the Render dashboard |
| Containers | Yes | Multi-stage Dockerfile, non-root user, healthcheck, `.dockerignore` excludes env files |
| CI/CD | Yes | `test` and `docker` checks, protected `main`, deploy only after CI passes |
| Type hints | Partly | See #1 |
| Logging | Partly | See #4 |
| API documentation | No | See #9 |
| Accessibility | Partly | See #10 |
| Frontend tests | No | None |

## Open items

1. **Frontend does not match the API (blocking for the product).** `frontend/static/js/app.js` requests `/api/stats?group_by=city`, which does not exist; the stats routes are `/api/stats/by-amenity` and `/api/stats/by-canton`. `map.js` expects an array but `/api/amenities` returns a `FeatureCollection`. Fix both, show a message when a request fails (#11), and add a smoke test.
2. **Map volume.** The API returns at most 5,000 features per request (default 2,000) while there are 15,217 main points; load by viewport (`bbox`) or cluster markers.
3. **API documentation.** Add an OpenAPI file or generate one; keep the routes table in `docs/components.md` in sync.
4. **Type checking and logging configuration.** Add the missing annotations, run `mypy` or `pyright` in CI, and configure logging (format, level from the environment) once in `create_app`.
5. **Startup validation of `MONGO_URI`/`MONGO_DB_NAME`** (fail early with a clear message).
6. **Coverage measurement** (`pytest --cov`) and a frontend smoke test.
7. **Accessibility pass** for the map and the chart.

## Verdict

The backend, data loading and delivery pipeline meet the project's needs and are covered by tests and CI. The remaining work is concentrated in the frontend (broken against the current API, no error handling) and in documentation and tooling polish.
