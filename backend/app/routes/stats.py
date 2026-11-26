from flask import Blueprint, Response, current_app, jsonify, request

from app.services import amenity_service, tag_values
from app.validation import is_safe_identifier

stats_bp = Blueprint("stats", __name__)

MAX_MUNICIPALITIES = 50


@stats_bp.get("")
def grouped_stats() -> Response | tuple[dict[str, str], int]:
    """Return detailed statistics for the requested grouping."""
    group_by = request.args.get("group_by")
    if group_by != "canton":
        return {"error": "group_by must be canton"}, 400

    return jsonify(amenity_service.stats_by_canton(current_app.db))


@stats_bp.get("/meta")
def meta() -> Response:
    """Return the OSM data date and the time of the last import."""
    return jsonify(amenity_service.import_info(current_app.db))


@stats_bp.get("/completeness")
def completeness() -> Response | tuple[dict[str, str], int]:
    """Return how many points have each reported OSM tag, optionally for one type."""
    amenity_type = request.args.get("type")
    if not is_safe_identifier(amenity_type):
        return {"error": "type must be a short alphanumeric identifier"}, 400
    return jsonify(amenity_service.tag_completeness(current_app.db, amenity_type))


@stats_bp.get("/by-municipality")
def by_municipality() -> Response | tuple[dict[str, str], int]:
    """Return the municipalities with the most points, optionally for one type."""
    amenity_type = request.args.get("type")
    if not is_safe_identifier(amenity_type):
        return {"error": "type must be a short alphanumeric identifier"}, 400
    limit = request.args.get("limit", "10")
    if not limit.isdigit() or not 1 <= int(limit) <= MAX_MUNICIPALITIES:
        return {"error": f"limit must be between 1 and {MAX_MUNICIPALITIES}"}, 400
    return jsonify(amenity_service.top_municipalities(current_app.db, amenity_type, int(limit)))


@stats_bp.get("/municipalities-without-water")
def municipalities_without_water() -> Response | tuple[dict[str, str], int]:
    """Return how many municipalities have no drinking-water point, and the top ones by fallback places."""
    limit = request.args.get("limit", "10")
    if not limit.isdigit() or not 1 <= int(limit) <= MAX_MUNICIPALITIES:
        return {"error": f"limit must be between 1 and {MAX_MUNICIPALITIES}"}, 400
    return jsonify(amenity_service.municipalities_without_water(current_app.db, int(limit)))


@stats_bp.get("/tag-values")
def tag_value_classes() -> Response | tuple[dict[str, str], int]:
    """Return what the main tags say (value classes, unusual, missing), optionally for one type."""
    amenity_type = request.args.get("type")
    if not is_safe_identifier(amenity_type):
        return {"error": "type must be a short alphanumeric identifier"}, 400
    return jsonify(tag_values.tag_value_classes(current_app.db, amenity_type))


@stats_bp.get("/data-quality")
def data_quality() -> Response:
    """Return data-quality figures for drinking-water points."""
    return jsonify(tag_values.data_quality(current_app.db))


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
