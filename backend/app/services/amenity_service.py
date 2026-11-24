"""Business logic for querying amenities. Keeps Mongo queries out of routes."""

from typing import Any

from pymongo.database import Database

# Approximate canton areas in km², rounded from official canton area figures.
CANTON_AREAS_KM2 = {
    "AG": 1404, "AI": 173, "AR": 243, "BE": 5959, "BL": 518,
    "BS": 37, "FR": 1671, "GE": 282, "GL": 685, "GR": 7105,
    "JU": 838, "LU": 1494, "NE": 803, "NW": 276, "OW": 491,
    "SG": 2026, "SH": 298, "SO": 791, "SZ": 908, "TG": 991,
    "TI": 2812, "UR": 1077, "VD": 3212, "VS": 5224, "ZG": 239,
    "ZH": 1729,
}

# Stored for the loader/migrations, not part of the API contract.
_INTERNAL_FIELDS = {"location", "load_id", "schema_version"}


def find_amenities(
    db: Database,
    bbox: list[float] | None = None,
    amenity_type: str | None = None,
    limit: int = 2000,
    skip: int = 0,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Query amenities with optional bounding box, type and category filters."""
    query: dict[str, Any] = {}
    if amenity_type:
        query["amenity"] = amenity_type
    if category:
        query["category"] = category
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


def stats_by_canton(db: Database) -> list[dict[str, Any]]:
    """Return per-canton totals, amenity/category breakdowns and density."""
    pipeline = [
        {
            "$group": {
                "_id": {
                    "canton": "$canton",
                    "amenity": "$amenity",
                    "category": "$category",
                },
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id.canton": 1, "_id.amenity": 1}},
    ]
    grouped: dict[str, dict[str, Any]] = {}
    for row in db.amenities.aggregate(pipeline):
        key = row["_id"]
        canton = key.get("canton")
        if not canton:
            continue
        result = grouped.setdefault(
            canton,
            {"canton": canton, "total": 0, "by_amenity": {},
             "by_category": {"main": 0, "fallback": 0}},
        )
        count = row["count"]
        amenity = key.get("amenity")
        category = key.get("category")
        result["total"] += count
        if amenity:
            result["by_amenity"][amenity] = (
                result["by_amenity"].get(amenity, 0) + count
            )
        if category in result["by_category"]:
            result["by_category"][category] += count

    for canton, result in grouped.items():
        area = CANTON_AREAS_KM2.get(canton)
        if area:
            result["main_per_km2"] = round(result["by_category"]["main"] / area, 4)
    return sorted(grouped.values(), key=lambda item: item["canton"])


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
