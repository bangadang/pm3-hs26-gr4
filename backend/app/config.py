import os


class BaseConfig:
    """Base configuration shared by all environments."""

    # No default: ProductionConfig inherits None and create_app refuses to start
    # without SECRET_KEY. Dev/Testing override with safe local values.
    SECRET_KEY = os.environ.get("SECRET_KEY")
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "osm")
    # Comma-separated list of allowed CORS origins. "*" permits any (fine for
    # local dev); tighten in production via the CORS_ORIGINS Render env var.
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*").split(",")
    JSON_SORT_KEYS = False


class DevelopmentConfig(BaseConfig):
    """Debug-enabled configuration for local development."""

    DEBUG = True
    SECRET_KEY = BaseConfig.SECRET_KEY or "dev-secret-change-me"


class ProductionConfig(BaseConfig):
    """Production configuration with debug disabled."""

    DEBUG = False


class TestingConfig(BaseConfig):
    """Testing configuration using an isolated test database."""

    TESTING = True
    SECRET_KEY = "testing-secret"
    MONGO_URI = "mongodb://localhost:27017/osm_test"


_CONFIGS = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config():
    """Return the config class matching FLASK_ENV (default: production)."""
    env = os.environ.get("FLASK_ENV", "production")
    return _CONFIGS.get(env, ProductionConfig)
