"""Business logic for querying amenities. Keeps Mongo queries out of routes."""

from typing import Any

from pymongo.database import Database

# Stored for the loader/migrations, not part of the API contract.
_INTERNAL_FIELDS = {"location", "load_id", "schema_version"}


def find_amenities(
    db: Database,
    bbox: list[float] | None = None,
    amenity_type: str | None = None,
    limit: int = 2000,
    skip: int = 0,
) -> list[dict[str, Any]]:
    """Query amenities with optional bounding box and type filters."""
    query: dict[str, Any] = {}
    if amenity_type:
        query["amenity"] = amenity_type
    if bbox:
        # bbox = [min_lon, min_lat, max_lon, max_lat]
        query["location"] = {
            "$geoWithin": {
                "$box": [[bbox[0], bbox[1]], [bbox[2], bbox[3]]]
            }
        }
    cursor = db.amenities.find(query, {"_id": 0}).skip(skip).limit(limit)
    return list(cursor)


def to_geojson(amenities: list[dict[str, Any]]) -> dict[str, Any]:
    """Convert a list of amenity documents to a GeoJSON FeatureCollection."""
    features = []
    for a in amenities:
        loc = a.get("location", {})
        coords = loc.get("coordinates")
        if not coords:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": coords},
                "properties": {
                    k: v for k, v in a.items() if k not in _INTERNAL_FIELDS
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def count_by_amenity(
    db: Database, canton: str | None = None
) -> list[dict[str, Any]]:
    """Return amenity counts grouped by type, optionally filtered by canton."""
    match: dict[str, Any] = {}
    if canton:
        match["canton"] = canton
    pipeline = [
        {"$match": match} if match else {"$match": {}},
        {"$group": {"_id": "$amenity", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    results = db.amenities.aggregate(pipeline)
    return [{"amenity": r["_id"], "count": r["count"]} for r in results]


def count_by_canton(
    db: Database, amenity_type: str | None = None
) -> list[dict[str, Any]]:
    """Return amenity counts grouped by canton, optionally filtered by type."""
    match: dict[str, Any] = {}
    if amenity_type:
        match["amenity"] = amenity_type
    pipeline = [
        {"$match": match} if match else {"$match": {}},
        {"$group": {"_id": "$canton", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    results = db.amenities.aggregate(pipeline)
    return [{"canton": r["_id"], "count": r["count"]} for r in results]
