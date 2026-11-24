from flask import Blueprint, Response, current_app, jsonify, request

from app.services import nearest_service
from app.validation import parse_nearest_args

nearest_bp = Blueprint("nearest", __name__)


@nearest_bp.get("")
def nearest() -> Response | tuple[dict[str, str], int]:
    """Return the nearest drinking-water points (or fallbacks) as GeoJSON with distances."""
    try:
        lat, lon, radius = parse_nearest_args(request.args)
    except ValueError as exc:
        return {"error": str(exc)}, 400

    category = request.args.get("category")
    if category is not None and category not in nearest_service.CATEGORY_CHOICES:
        return {"error": "category must be main, fallback or all"}, 400

    filters = request.args.getlist("filter")
    unknown = [name for name in filters if name not in nearest_service.FILTERS]
    if unknown:
        allowed = ", ".join(nearest_service.FILTERS)
        return {"error": f"filter must be one of {allowed}"}, 400

    return jsonify(
        nearest_service.find_nearest(
            current_app.db, lat, lon, radius, category, filters
        )
    )
