---
name: flask-web
description: Use when building, reviewing, testing, or deploying modern Flask applications; covers app factories, blueprints, routes, templates, configuration, MongoDB integration, security, APIs, pytest, and deployment.
---

# Flask Web Development

Use this workflow for Flask changes in this project. Target Flask 3.x and Python 3.12. Keep HTTP concerns in routes, business and query logic in services, MongoDB lifecycle in the database layer, and browser presentation in templates and static assets.

## Workflow

1. Read the affected route, service, app factory, neighboring tests, and project configuration before editing.
2. Identify the owning boundary: app setup, configuration, route contract, service behavior, persistence, template, or static asset.
3. Define request inputs, response shape, status codes, error behavior, and external dependencies before implementation.
4. Implement the smallest change using the patterns below. Preserve existing route names, blueprint prefixes, and public JSON contracts unless a breaking change is intentional.
5. Add focused pytest coverage for the route or service behavior, including invalid input and external failure paths where relevant.
6. Run the narrow test first, then `uv run pytest`. Run linting, type checking, or security checks when configured.
7. Review configuration, secrets, database cleanup, error leakage, and the diff before finishing.

## Application factory

- Keep app construction in `create_app` so tests and different environments can create isolated applications.
- Load defaults first, then apply explicit test or environment overrides with `app.config.from_mapping` and `app.config.update`.
- Initialize extensions from configuration and register blueprints during app creation.
- Keep import-time code free of network connections, database writes, and application-global mutable state.
- Register teardown handlers for resources that need cleanup. This project closes `app.extensions["mongo_database"]` during app-context teardown.
- Keep factory setup deterministic. Do not start workers, import production data, or make external requests while creating the app.

Example:

```python
from flask import Flask

from .config import load_config
from .database import MongoDatabase
from .routes import api


def create_app(test_config=None):
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_mapping(load_config())
    if test_config:
        app.config.update(test_config)

    app.extensions["mongo_database"] = MongoDatabase(app.config)
    app.register_blueprint(api)

    @app.teardown_appcontext
    def close_database(_error=None):
        app.extensions["mongo_database"].close()

    return app
```

## Blueprints and route organization

- Group routes by feature or interface, not by HTTP verb alone.
- Give each blueprint a stable name and explicit `url_prefix`, such as the project's `api` blueprint with `/api`.
- Keep route functions thin: parse and validate HTTP input, call a service, and translate the result into a response.
- Put reusable query and domain logic in services. Do not make services import `request`, `session`, or `current_app` when dependencies can be passed explicitly.
- Avoid circular imports by keeping the app factory above blueprints and services in the dependency direction.
- Use route decorators and explicit methods. Prefer `@api.get` or `@api.post` when only one method is supported.

Example:

```python
from flask import Blueprint, current_app, jsonify, request

from .services import count_by_field

api = Blueprint("api", __name__, url_prefix="/api")


@api.get("/stats")
def stats():
    group_by = request.args.get("group_by", "city")
    fields = {"city": "addr_city", "canton": "canton"}
    if group_by not in fields:
        return {"error": "group_by must be city or canton"}, 400

    database = current_app.extensions["mongo_database"]
    items = count_by_field(database.amenities, fields[group_by])
    return jsonify({"group_by": group_by, "items": items})
```

## Request validation and responses

- Validate query parameters, JSON bodies, path variables, and content types at the HTTP boundary.
- Normalize input once and pass validated values to services. Do not repeat request parsing in database code.
- Use clear status codes: `200` for successful reads, `201` for created resources, `204` for successful empty responses, `400` for malformed input, `401` for unauthenticated access, `403` for forbidden access, `404` for missing resources, and `409` for conflicts.
- Return one stable JSON error shape for API failures, for example `{"error": "..."}`. Do not return stack traces or database exception details to clients.
- Use `jsonify` or Flask's supported dict/list return values consistently. Ensure values are JSON serializable before returning them.
- Avoid accepting arbitrary MongoDB field names from clients. Map approved public values to an allowlist, as `/stats` maps `city` and `canton` to known fields.
- Bound pagination, limits, and free-text input. Reject impossible coordinates and unsupported enum-like values.

## Templates and static files

- Use `render_template` for server-rendered HTML and keep presentation logic in Jinja templates.
- Keep user-controlled content escaped by default. Use `|safe` only for trusted, deliberately generated markup.
- Pass explicit view data rather than reading global state in templates.
- Keep CSS, browser JavaScript, images, and other assets under the configured static directory. Use `url_for("static", filename=...)` in templates.
- Keep API payloads and browser rendering separate: routes expose data, while `static/js` decides how maps and charts display it.
- Do not embed secrets, database URLs, or untrusted raw HTML in templates or JavaScript.

## Configuration and environment

- Keep non-secret defaults in configuration code and read deployment-specific values from environment variables.
- Never commit secrets or production credentials. Keep `.env` ignored and document required variables in `.env.example`.
- Apply test overrides through `create_app({"TESTING": True, ...})`; do not mutate production configuration globally in tests.
- Use separate configuration for development, testing, and production where behavior or resource safety differs.
- Fail clearly when a required production setting is absent. Do not silently use local development defaults in production.
- Keep configuration keys named consistently and access them through `current_app.config` or injected configuration.

## MongoDB integration

- Keep `MongoClient` creation and closing in the database abstraction. Routes should access the registered database dependency, not construct clients per request.
- Pass collections or a repository dependency into services so query logic is independently testable.
- Project boundary: the database object is registered as `app.extensions["mongo_database"]`, and services receive collections such as `database.amenities`.
- Project data boundary: preserve OSM IDs and GeoJSON coordinate order `[longitude, latitude]`; keep fetching and normalization in `backend/data_import/` (`fetch_osm.py`, `load_to_mongo.py`), not routes.
- Use projections to avoid returning internal fields such as `_id` when the API does not need them.
- Validate and allowlist sort, group, and filter fields before constructing MongoDB queries.
- Add indexes for production query patterns and keep query limits explicit.
- Do not interpolate untrusted field names or operators into queries. Do not expose raw database documents as an accidental API contract.

## Error handling

- Handle expected validation and domain errors near the boundary with a stable client response.
- Register centralized handlers for repeated errors such as `404`, `405`, `400`, and domain exceptions.
- Log unexpected failures with request context on the server, but return a generic response to clients.
- Do not catch `Exception` merely to return success, and do not use bare `except:`.
- Preserve useful status codes when converting service errors into API responses.
- In debug mode, use the debugger only locally; never enable debug mode in production.

Example:

```python
from flask import jsonify


class InvalidAmenity(ValueError):
    pass


def register_error_handlers(app):
    @app.errorhandler(InvalidAmenity)
    def handle_invalid_amenity(error):
        return jsonify({"error": str(error)}), 400

    @app.errorhandler(404)
    def handle_not_found(_error):
        return jsonify({"error": "resource not found"}), 404
```

## API design

- Define endpoint contracts before implementation: method, path, inputs, response schema, status codes, and error cases.
- Keep collection endpoints bounded and predictable. Add pagination before returning unbounded database results.
- Use consistent naming and JSON shapes across endpoints. Avoid changing a field's type based on optional input.
- Prefer explicit API versioning when compatibility requirements justify it; do not add a version prefix speculatively.
- Do not expose internal MongoDB `_id` values or implementation-specific fields unless they are part of the documented contract.
- For browser-facing APIs, configure CORS narrowly and only when cross-origin access is required.

## Authentication and authorization

- Authenticate before loading protected resources and authorize every action against the current user or role.
- Store only password hashes, never plaintext passwords. Use established Flask-compatible security libraries rather than implementing cryptography.
- Keep session cookies secure in production: `HttpOnly`, `Secure`, and an appropriate `SameSite` policy.
- Protect state-changing cookie-authenticated requests against CSRF.
- Do not treat a hidden UI control as authorization. Enforce access rules in the route or service.
- Keep authentication failures uniform enough to avoid leaking whether an account exists.

## Security

- Keep `SECRET_KEY` and database credentials outside source control.
- Validate uploaded files, URLs, coordinates, and JSON sizes before processing them.
- Escape template output and avoid dynamic HTML construction from untrusted data.
- Apply rate limits and request-size limits to public or expensive endpoints where appropriate.
- Use parameterized database APIs and allowlists for dynamic query parts.
- Set production security headers and serve through HTTPS. Do not rely on Flask's development server for production hosting.
- Log security-relevant events without logging passwords, tokens, cookies, or full sensitive payloads.

## pytest testing

- Create the app with `create_app({"TESTING": True})` and use `app.test_client()` for route behavior.
- Use fixtures for the app, client, application context, and isolated database or fake repository setup. Keep fixture scope no broader than necessary.
- Test response status, JSON shape, important headers, and observable side effects. Do not assert private Flask internals.
- Use `pytest.mark.parametrize` for equivalent input/output cases and `pytest.raises` for service-level exceptions.
- Use `monkeypatch` or injected fakes at external boundaries. Do not connect to the real MongoDB server in unit tests unless the test is explicitly an integration test.
- Test both successful requests and rejected input, including unsupported `group_by`, missing fields, malformed JSON, authentication failures, and database errors where applicable.
- Add a regression test for every fixed route or service bug.
- Run the focused test first, then the project suite with `uv run pytest`.

Example:

```python
import pytest

from server import create_app


@pytest.fixture
def client():
    app = create_app({"TESTING": True})
    with app.test_client() as client:
        yield client


def test_health_endpoint(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


@pytest.mark.parametrize("group_by", ["country", "postcode", "unknown"])
def test_stats_rejects_unsupported_group(client, group_by):
    response = client.get(f"/api/stats?group_by={group_by}")

    assert response.status_code == 400
    assert response.json["error"]
```

## Deployment

- Use a production WSGI server such as Gunicorn or Waitress as appropriate for the platform; do not deploy with `flask run`.
- Keep debug mode disabled and configure trusted proxy behavior deliberately when behind a reverse proxy.
- Set production secrets and database URLs through the deployment environment.
- Add health checks that verify application readiness without exposing sensitive configuration.
- Configure structured logs, timeouts, worker counts, database connection behavior, and graceful shutdown for the deployment environment.
- Run migrations, index creation, or data imports as explicit release operations, not as hidden app-start side effects.

## Common Flask antipatterns

- A module-level `app = Flask(__name__)` with extensions and database clients created during import.
- Fat route functions that parse requests, build MongoDB queries, apply business rules, and render multiple response formats.
- Creating a new `MongoClient` for every request or leaving clients open after teardown.
- Accepting arbitrary query field names or MongoDB operators directly from request input.
- Returning raw database documents, internal `_id` values, stack traces, or exception text to clients.
- Using `request`, `session`, or `current_app` deep inside reusable service functions when dependencies could be passed explicitly.
- Tests that depend on a running production database, global app state, real network calls, or exact private call order.
- Hard-coded secrets, debug mode in production, permissive CORS, missing CSRF protection, and unescaped template output.

## Pattern and antipattern examples

### App setup

Bad:

```python
app = Flask(__name__)
client = MongoClient(os.environ["MONGO_URI"])

@app.get("/items")
def items():
    return list(client.db.items.find())
```

Better:

```python
def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(load_config())
    if test_config:
        app.config.update(test_config)
    app.extensions["repository"] = ItemRepository(app.config)
    app.register_blueprint(items_blueprint)
    return app
```

### Route and service boundaries

Bad:

```python
@api.get("/amenities")
def amenities():
    documents = current_app.extensions["mongo_database"].amenities.find(
        {"amenity": request.args.get("amenity")}
    )
    return jsonify(list(documents))
```

Better:

```python
@api.get("/amenities")
def amenities():
    amenity = request.args.get("amenity", "drinking_water")
    if amenity not in {"drinking_water"}:
        return {"error": "unsupported amenity"}, 400

    database = current_app.extensions["mongo_database"]
    return jsonify(list_amenities(database.amenities, amenity))
```

### Testing

Bad:

```python
def test_stats():
    response = requests.get("http://localhost:5000/api/stats")
    assert response.ok
```

Better:

```python
def test_stats_rejects_unknown_group(client):
    response = client.get("/api/stats?group_by=country")

    assert response.status_code == 400
    assert response.json == {"error": "group_by must be city or canton"}
```

## Completion checklist

- `create_app` owns setup, configuration overrides, extension registration, and teardown.
- Blueprints have clear prefixes and route functions keep HTTP concerns at the boundary.
- Services are independently testable and do not depend unnecessarily on Flask globals.
- Inputs are validated and dynamic database fields use allowlists.
- Responses have stable JSON shapes and intentional status codes.
- Templates escape untrusted content and static assets use Flask URL generation.
- Secrets, debug mode, CORS, CSRF, cookies, and database access are production-appropriate.
- pytest covers success, validation failures, edge cases, and regressions without requiring live external services.
- `uv run pytest` passes and the diff contains no unrelated changes.
