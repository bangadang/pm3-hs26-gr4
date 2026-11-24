from flask import Blueprint, current_app, render_template

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index() -> str:
    """Render the map page."""
    return render_template("index.html")


@pages_bp.get("/statistik")
def statistik() -> str:
    """Render the statistics page."""
    return render_template("statistik.html")


@pages_bp.get("/health")
def health() -> dict[str, str] | tuple[dict[str, str], int]:
    """Return service health status, verifying MongoDB connectivity."""
    try:
        current_app.db.command("ping")
    except Exception as exc:
        current_app.logger.warning("Health check failed: %s", exc)
        return {"status": "degraded", "error": "database unreachable"}, 503
    return {"status": "ok"}
