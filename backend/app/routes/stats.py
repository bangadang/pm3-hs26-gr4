from flask import Blueprint, current_app, jsonify, request

from app.services import amenity_service

stats_bp = Blueprint("stats", __name__)


@stats_bp.get("/by-amenity")
def by_amenity():
    """GET /api/stats/by-amenity?canton=ZH -> counts per amenity type."""
    db = current_app.db
    canton = request.args.get("canton")
    return jsonify(amenity_service.count_by_amenity(db, canton=canton))


@stats_bp.get("/by-canton")
def by_canton():
    """GET /api/stats/by-canton?type=restaurant -> counts per canton."""
    db = current_app.db
    amenity_type = request.args.get("type")
    return jsonify(amenity_service.count_by_canton(db, amenity_type=amenity_type))
