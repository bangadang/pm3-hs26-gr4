"""Nearest-point search: main points within a radius, fallbacks if there are none."""

from collections.abc import Iterable
from typing import Any

from pymongo.database import Database

from app.services.amenity_service import to_geojson

MAX_RESULTS = 10

# Values of the `category` parameter; "all" mixes both categories by distance.
CATEGORY_CHOICES = ("main", "fallback", "all")

# Attribute filters (`filter` parameter, repeatable) and the categories they apply
# to. "bottle" and "wheelchair" need an explicit yes; "year_round" and "free" only
# drop points known to be seasonal or to charge, because most fountains carry no
# such tag and are year-round and free. frontend/static/js/filters.js mirrors this.
FILTERS: dict[str, tuple[dict[str, Any], tuple[str, ...]]] = {
    "bottle": ({"tags.bottle": "yes"}, ("main",)),
    "wheelchair": ({"tags.wheelchair": "yes"}, ("main", "fallback")),
    "year_round": ({"tags.seasonal": {"$in": [None, "no"]}}, ("main",)),
    "free": ({"tags.fee": {"$ne": "yes"}}, ("main",)),
}


# Never suggested as "nearest": points OSM marks as not drinkable (drinking water
# only; a restaurant's drinking_water tag says nothing about its tap) or as not
# open to the public. They stay on the map, where the popup explains why.
NOT_DRINKABLE = ("no", "legal:no", "legal=no", "untreated")
NOT_PUBLIC = ("private", "no")
EXCLUSIONS: dict[str, dict[str, Any]] = {
    "main": {"tags.drinking_water": {"$nin": list(NOT_DRINKABLE)},
             "tags.access": {"$nin": list(NOT_PUBLIC)}},
    "fallback": {"tags.access": {"$nin": list(NOT_PUBLIC)}},
}


def _category_query(category: str, filters: Iterable[str]) -> dict[str, Any]:
    """Query for one category with the filters that apply to it."""
    query: dict[str, Any] = {"category": category, **EXCLUSIONS[category]}
    for name in filters:
        condition, categories = FILTERS[name]
        if category in categories:
            query.update(condition)
    return query


def _near(
    db: Database,
    lat: float,
    lon: float,
    radius_m: float,
    categories: tuple[str, ...],
    filters: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """Return up to MAX_RESULTS documents of the given categories, nearest first,
    with `distance_m`."""
    filters = tuple(filters)
    queries = [_category_query(category, filters) for category in categories]
    query = queries[0] if len(queries) == 1 else {"$or": queries}
    pipeline = [
        {
            "$geoNear": {  # must be the first stage; uses the 2dsphere index on `location`
                "near": {"type": "Point", "coordinates": [lon, lat]},
                "distanceField": "distance_m",
                "maxDistance": radius_m,
                "spherical": True,
                "query": query,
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
    db: Database,
    lat: float,
    lon: float,
    radius_m: float,
    category: str | None = None,
    filters: Iterable[str] = (),
) -> dict[str, Any]:
    """Return a GeoJSON FeatureCollection of the nearest points.

    Without `category`: `main` points (drinking water); if there is none within
    the radius, `fallback` points are returned and the collection has
    `"fallback": true`. With `category` ("main", "fallback" or "all"): exactly
    those points, no automatic fallback. `filters` are names from FILTERS.
    Points matching EXCLUSIONS (not drinkable, private) are never returned.
    """
    filters = tuple(filters)
    if category is not None:
        categories = ("main", "fallback") if category == "all" else (category,)
        amenities = _near(db, lat, lon, radius_m, categories, filters)
        return {**to_geojson(amenities), "fallback": False}

    amenities = _near(db, lat, lon, radius_m, ("main",), filters)
    is_fallback = not amenities
    if is_fallback:
        amenities = _near(db, lat, lon, radius_m, ("fallback",), filters)
    return {**to_geojson(amenities), "fallback": is_fallback}
