import sys
from pathlib import Path
from typing import Iterator

import pytest

_root = Path(__file__).parents[2]
# Needed for `import backend.*` (e.g. backend.app, backend.data_import)
sys.path.insert(0, str(_root))
# Needed for `from app.* import ...` used internally by backend/app
sys.path.insert(0, str(_root / "backend"))

MONGO_IMAGE = "mongo:7.0.14"


def pytest_configure(config: pytest.Config) -> None:
    """Register custom marks so pytest -m works without warnings."""
    config.addinivalue_line(
        "markers",
        "integration: tests that require a MongoDB container (via testcontainers)",
    )


def _docker_available() -> tuple[bool, str]:
    """Return (available, reason) for whether Docker can be reached."""
    try:
        import docker

        docker.from_env().ping()
    except Exception as exc:
        return False, str(exc)
    return True, ""


@pytest.fixture(scope="session")
def mongo_container() -> Iterator[str]:
    """Spin up an ephemeral MongoDB container (once per session) and yield its URI."""
    available, reason = _docker_available()
    if not available:
        pytest.skip(
            f"Docker not reachable: {reason}. "
            "See backend/tests/README.md for WSL/Docker Desktop setup."
        )

    from pymongo import MongoClient
    from testcontainers.community.mongodb import MongoDbContainer

    container = MongoDbContainer(MONGO_IMAGE)
    container.start()
    try:
        url = container.get_connection_url()
        # Explicit readiness wait: the container is "started" before the mongod
        # inside it is accepting authenticated connections, which trips the
        # short production serverSelectionTimeoutMS in later tests.
        with MongoClient(url, serverSelectionTimeoutMS=15000) as probe:
            probe.admin.command("ping")
        yield url
    finally:
        container.stop()


@pytest.fixture(scope="session")
def _test_config(mongo_container: str):
    """Build a TestingConfig subclass pointed at the ephemeral MongoDB."""
    from backend.app.config import TestingConfig

    class _ContainerConfig(TestingConfig):
        MONGO_URI = mongo_container
        MONGO_DB_NAME = "osm_test"

    return _ContainerConfig


@pytest.fixture(scope="session")
def _app(_test_config):
    """Session-scoped Flask app bound to the test container."""
    from backend.app import create_app

    flask_app = create_app(_test_config)
    collection = flask_app.db.amenities
    collection.create_index([("location", "2dsphere")])
    collection.create_index("amenity")
    collection.create_index("category")
    collection.create_index([("canton", 1), ("amenity", 1)])
    return flask_app


@pytest.fixture
def app(_app):
    """Per-test Flask app handle (shares the session container)."""
    return _app


@pytest.fixture
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture
def db(app):
    """PyMongo database bound to the test app."""
    return app.db


@pytest.fixture(autouse=True)
def _clean_db(request) -> Iterator[None]:
    """Truncate the amenities collection between tests that use the DB."""
    yield
    if "_app" in request.fixturenames or "app" in request.fixturenames:
        db = request.getfixturevalue("_app").db
        db.amenities.delete_many({})
        db.meta.delete_many({})
        db.municipalities.delete_many({})


@pytest.fixture
def seed_amenities(db) -> list[dict]:
    """Insert a known set of amenity docs covering filter cases."""
    docs = [
        {
            "osm_id": 1,
            "type": "node",
            "amenity": "drinking_water",
            "category": "main",
            "name": "Zurich Fountain",
            "canton": "ZH",
            "municipality": "Zürich",
            "municipality_bfs": 261,
            "location": {"type": "Point", "coordinates": [8.5417, 47.3769]},
            "tags": {"wheelchair": "yes"},
        },
        {
            "osm_id": 2,
            "type": "node",
            "amenity": "drinking_water",
            "category": "main",
            "name": "Bern Fountain",
            "canton": "BE",
            "municipality": "Bern",
            "municipality_bfs": 351,
            "location": {"type": "Point", "coordinates": [7.4474, 46.9480]},
        },
        {
            "osm_id": 3,
            "type": "node",
            "amenity": "drinking_water",
            "category": "main",
            "name": "Geneva Fountain",
            "canton": "GE",
            "location": {"type": "Point", "coordinates": [6.1432, 46.2044]},
        },
        {
            "osm_id": 4,
            "type": "node",
            "amenity": "restaurant",
            "category": "fallback",
            "name": "Zurich Restaurant",
            "canton": "ZH",
            "municipality": "Zürich",
            "municipality_bfs": 261,
            "location": {"type": "Point", "coordinates": [8.5500, 47.3800]},
            "tags": {"wheelchair": "no"},
        },
    ]
    db.amenities.insert_many(docs)
    return docs
