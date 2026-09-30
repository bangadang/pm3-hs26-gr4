from flask import Blueprint, current_app, jsonify, request

from app.services import amenity_service

amenities_bp = Blueprint("amenities", __name__)


@amenities_bp.get("")
def list_amenities():
    """GET /api/amenities?bbox=minLon,minLat,maxLon,maxLat&type=restaurant"""
    db = current_app.db

    bbox_param = request.args.get("bbox")
    bbox = [float(x) for x in bbox_param.split(",")] if bbox_param else None
    amenity_type = request.args.get("type")

    amenities = amenity_service.find_amenities(db, bbox=bbox, amenity_type=amenity_type)
    return jsonify(amenity_service.to_geojson(amenities))


@amenities_bp.get("/types")
def list_types():
    """GET /api/amenities/types -> distinct amenity values, for filter dropdown."""
    db = current_app.db
    types = db.amenities.distinct("amenity")
    return jsonify(sorted(types))
