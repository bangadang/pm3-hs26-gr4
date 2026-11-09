from flask import Blueprint, Response, current_app, jsonify, request

from app.services import amenity_service
from app.validation import is_safe_identifier

amenities_bp = Blueprint("amenities", __name__)

DEFAULT_LIMIT = 2000
MAX_LIMIT = 5000
CATEGORIES = ("main", "fallback")


@amenities_bp.get("")
def list_amenities() -> Response | tuple[dict[str, str], int]:
    """Return amenities as GeoJSON, optionally filtered by bbox and type."""
    db = current_app.db

    bbox_param = request.args.get("bbox")
    bbox = None
    if bbox_param:
        try:
            parts = [float(x) for x in bbox_param.split(",")]
        except ValueError:
            return {"error": "bbox must be four comma-separated numbers"}, 400
        if len(parts) != 4:
            return {
                "error": "bbox must have exactly four values: minLon,minLat,maxLon,maxLat"
            }, 400
        bbox = parts

    amenity_type = request.args.get("type")
    if not is_safe_identifier(amenity_type):
        return {"error": "type must be a short alphanumeric identifier"}, 400

    category = request.args.get("category")
    if category is not None and category not in CATEGORIES:
        return {"error": "category must be main or fallback"}, 400

    try:
        limit = int(request.args.get("limit", DEFAULT_LIMIT))
        skip = int(request.args.get("skip", 0))
    except ValueError:
        return {"error": "limit and skip must be integers"}, 400
    if not 1 <= limit <= MAX_LIMIT:
        return {"error": f"limit must be between 1 and {MAX_LIMIT}"}, 400
    if skip < 0:
        return {"error": "skip must be non-negative"}, 400

    amenities = amenity_service.find_amenities(
        db, bbox=bbox, amenity_type=amenity_type, limit=limit, skip=skip,
        category=category,
    )
    return jsonify(amenity_service.to_geojson(amenities))


@amenities_bp.get("/types")
def list_types() -> Response:
    """Return a sorted list of distinct amenity type values."""
    db = current_app.db
    types = db.amenities.distinct("amenity")
    return jsonify(sorted(types))
