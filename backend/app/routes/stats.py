from flask import Blueprint, Response, current_app, jsonify, request

from app.services import amenity_service
from app.validation import is_safe_identifier

stats_bp = Blueprint("stats", __name__)


@stats_bp.get("")
def grouped_stats() -> Response | tuple[dict[str, str], int]:
    """Return detailed statistics for the requested grouping."""
    group_by = request.args.get("group_by")
    if group_by != "canton":
        return {"error": "group_by must be canton"}, 400

    return jsonify(amenity_service.stats_by_canton(current_app.db))


@stats_bp.get("/by-amenity")
def by_amenity() -> Response | tuple[dict[str, str], int]:
    """Return amenity counts grouped by type, optionally filtered by canton."""
    canton = request.args.get("canton")
    if not is_safe_identifier(canton):
        return {"error": "canton must be a short alphanumeric identifier"}, 400

    db = current_app.db
    return jsonify(amenity_service.count_by_amenity(db, canton=canton))


@stats_bp.get("/by-canton")
def by_canton() -> Response | tuple[dict[str, str], int]:
    """Return amenity counts grouped by canton, optionally filtered by amenity type."""
    amenity_type = request.args.get("type")
    if not is_safe_identifier(amenity_type):
        return {"error": "type must be a short alphanumeric identifier"}, 400

    db = current_app.db
    return jsonify(amenity_service.count_by_canton(db, amenity_type=amenity_type))
