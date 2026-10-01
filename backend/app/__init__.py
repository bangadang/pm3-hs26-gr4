from flask import Flask
from flask_cors import CORS

from app.config import get_config
from app.extensions import init_mongo


def create_app(config_object=None):
    """Application factory.

    Using a factory (instead of a module-level `app`) keeps the app
    configurable and testable: tests can create a fresh instance with
    a different config / mocked DB without import-order side effects.
    """
    app = Flask(
        __name__,
        template_folder="../../frontend/templates",
        static_folder="../../frontend/static",
    )
    app.config.from_object(config_object or get_config())

    CORS(app)
    init_mongo(app)

    from app.routes.pages import pages_bp
    from app.routes.amenities import amenities_bp
    from app.routes.stats import stats_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(amenities_bp, url_prefix="/api/amenities")
    app.register_blueprint(stats_bp, url_prefix="/api/stats")

    return app
