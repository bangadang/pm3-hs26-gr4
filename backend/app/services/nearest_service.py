"""Nearest-point search: main points within a radius, fallbacks if there are none."""

from typing import Any

from pymongo.database import Database

from app.services.amenity_service import to_geojson

MAX_RESULTS = 10


def _near(
    db: Database, lat: float, lon: float, radius_m: float, category: str
) -> list[dict[str, Any]]:
    """Return up to MAX_RESULTS documents of one category, nearest first, with `distance_m`."""
    pipeline = [
        {
            "$geoNear": {  # must be the first stage; uses the 2dsphere index on `location`
                "near": {"type": "Point", "coordinates": [lon, lat]},
                "distanceField": "distance_m",
                "maxDistance": radius_m,
                "spherical": True,
                "query": {"category": category},
            }
        },
        {"$limit": MAX_RESULTS},
        {"$project": {"_id": 0}},
    ]
    results = list(db.amenities.aggregate(pipeline))
    for doc in results:
        doc["distance_m"] = round(doc["distance_m"])
    return results


def find_nearest(
    db: Database, lat: float, lon: float, radius_m: float
) -> dict[str, Any]:
    """Return a GeoJSON FeatureCollection of the nearest points.

    Uses `main` points (drinking water). If there is none within the radius,
    `fallback` points are returned and the collection has `"fallback": true`.
    """
    amenities = _near(db, lat, lon, radius_m, "main")
    is_fallback = not amenities
    if is_fallback:
        amenities = _near(db, lat, lon, radius_m, "fallback")
    return {**to_geojson(amenities), "fallback": is_fallback}
