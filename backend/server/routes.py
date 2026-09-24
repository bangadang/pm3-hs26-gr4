from flask import Blueprint, current_app, jsonify, request

from .services import count_by_field, list_amenities

api = Blueprint("api", __name__, url_prefix="/api")


@api.get("/health")
def health():
    return {"status": "ok"}


@api.get("/amenities")
def amenities():
    amenity = request.args.get("amenity", "drinking_water")
    database = current_app.extensions["mongo_database"]
    return jsonify(list_amenities(database.amenities, amenity))


@api.get("/stats")
def stats():
    group_by = request.args.get("group_by", "city")
    allowed_fields = {"city": "addr_city", "canton": "canton"}
    if group_by not in allowed_fields:
        return {"error": "group_by must be city or canton"}, 400

    database = current_app.extensions["mongo_database"]
    return jsonify({"group_by": group_by, "items": count_by_field(database.amenities, allowed_fields[group_by])})
