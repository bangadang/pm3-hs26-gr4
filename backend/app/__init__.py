from flask import Flask, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from app.config import get_config
from app.extensions import init_mongo


def create_app(config_object=None):
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder="../../frontend/templates",
        static_folder="../../frontend/static",
    )
    app.config.from_object(config_object or get_config())

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY is not set. Set the SECRET_KEY environment variable "
            "to a strong secret before starting the app."
        )

    CORS(app)
    init_mongo(app)
    _register_error_handlers(app)

    from app.routes.amenities import amenities_bp
    from app.routes.nearest import nearest_bp
    from app.routes.pages import pages_bp
    from app.routes.stats import stats_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(amenities_bp, url_prefix="/api/amenities")
    app.register_blueprint(stats_bp, url_prefix="/api/stats")
    app.register_blueprint(nearest_bp, url_prefix="/api/nearest")

    return app


def _register_error_handlers(app: Flask) -> None:
    """Attach JSON error handlers so API clients never get an HTML error page."""

    @app.errorhandler(HTTPException)
    def _handle_http_exception(exc: HTTPException):
        return {"error": exc.description, "status": exc.code}, exc.code or 500

    @app.errorhandler(Exception)
    def _handle_unhandled_exception(exc: Exception):
        app.logger.exception(
            "Unhandled exception on %s %s", request.method, request.path
        )
        return {"error": "internal server error"}, 500
