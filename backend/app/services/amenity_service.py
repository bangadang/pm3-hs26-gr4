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

# Permanent resident population per canton, BFS STATPOP 2023 (as of 31.12.2023),
# rounded to the nearest thousand. Good enough for "per 10 000 inhabitants" ratios.
CANTON_POPULATION = {
    "AG": 727_000, "AI": 17_000, "AR": 56_000, "BE": 1_064_000, "BL": 296_000,
    "BS": 197_000, "FR": 341_000, "GE": 516_000, "GL": 42_000, "GR": 203_000,
    "JU": 74_000, "LU": 425_000, "NE": 177_000, "NW": 44_000, "OW": 39_000,
    "SG": 527_000, "SH": 86_000, "SO": 285_000, "SZ": 166_000, "TG": 294_000,
    "TI": 358_000, "UR": 38_000, "VD": 836_000, "VS": 359_000, "ZG": 131_000,
    "ZH": 1_606_000,
}

# OSM tags whose presence is reported on /statistik ("Vollständigkeit").
# The frontend picks the ones that make sense for the selected type.
COMPLETENESS_TAGS = (
    "name", "opening_hours", "wheelchair", "bottle", "fountain", "fee",
    "access", "seasonal", "operator", "website", "addr:street",
)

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
    """Return per-canton totals, breakdowns, density, area and population."""
    pipeline = [
        {
            "$group": {
                "_id": {
                    "canton": "$canton",
                    "amenity": "$amenity",
                    "category": "$category",
                },
                "count": {"$sum": 1},
                # Any wheelchair value counts as "specified" (yes, no, limited, ...).
                "wheelchair": {
                    "$sum": {"$cond": [{"$ifNull": ["$tags.wheelchair", False]}, 1, 0]}
                },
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
             "by_category": {"main": 0, "fallback": 0},
             "wheelchair_by_amenity": {}},
        )
        count = row["count"]
        amenity = key.get("amenity")
        category = key.get("category")
        result["total"] += count
        if amenity:
            result["by_amenity"][amenity] = (
                result["by_amenity"].get(amenity, 0) + count
            )
            result["wheelchair_by_amenity"][amenity] = (
                result["wheelchair_by_amenity"].get(amenity, 0) + row["wheelchair"]
            )
        if category in result["by_category"]:
            result["by_category"][category] += count

    for canton, result in grouped.items():
        area = CANTON_AREAS_KM2.get(canton)
        result["area_km2"] = area
        result["population"] = CANTON_POPULATION.get(canton)
        if area:
            result["main_per_km2"] = round(result["by_category"]["main"] / area, 4)
    return sorted(grouped.values(), key=lambda item: item["canton"])


def _type_match(amenity_type: str | None) -> dict[str, Any]:
    return {"amenity": amenity_type} if amenity_type else {}


def tag_completeness(db: Database, amenity_type: str | None = None) -> dict[str, Any]:
    """Return how many points (of one type, or all) have each COMPLETENESS_TAGS tag."""
    # $group output names may not contain dots or start with $, so tags are numbered.
    counters = {
        f"t{index}": {"$sum": {"$cond": [{"$ifNull": [f"$tags.{tag}", False]}, 1, 0]}}
        for index, tag in enumerate(COMPLETENESS_TAGS)
    }
    pipeline = [
        {"$match": _type_match(amenity_type)},
        {"$group": {"_id": None, "total": {"$sum": 1}, **counters}},
    ]
    row = next(db.amenities.aggregate(pipeline), None) or {}
    return {
        "total": row.get("total", 0),
        "tags": {tag: row.get(f"t{index}", 0) for index, tag in enumerate(COMPLETENESS_TAGS)},
    }


def top_municipalities(
    db: Database, amenity_type: str | None = None, limit: int = 10
) -> list[dict[str, Any]]:
    """Return the municipalities with the most points (of one type, or all)."""
    pipeline = [
        {"$match": {**_type_match(amenity_type), "municipality": {"$ne": None}}},
        # Grouped with the canton, since a municipality name can exist in several cantons.
        {"$group": {"_id": {"municipality": "$municipality", "canton": "$canton"},
                    "count": {"$sum": 1}}},
        {"$sort": {"count": -1, "_id.municipality": 1}},
        {"$limit": limit},
    ]
    return [
        {"municipality": row["_id"]["municipality"], "canton": row["_id"].get("canton"),
         "count": row["count"]}
        for row in db.amenities.aggregate(pipeline)
    ]


def municipalities_without_water(db: Database, limit: int = 10) -> dict[str, Any]:
    """Municipalities with no drinking-water point (category main), ranked by fallback places.

    Uses the municipalities collection written by the loader; before an import
    with municipality data it is empty and every count is 0.
    """
    counts: dict[int, dict[str, int]] = {}
    pipeline = [
        {"$match": {"municipality_bfs": {"$ne": None}}},
        {"$group": {"_id": {"bfs": "$municipality_bfs", "category": "$category"},
                    "count": {"$sum": 1}}},
    ]
    for row in db.amenities.aggregate(pipeline):
        key = row["_id"]
        counts.setdefault(key["bfs"], {})[key.get("category")] = row["count"]

    by_canton: dict[str, dict[str, int]] = {}
    without: list[dict[str, Any]] = []
    for municipality in db.municipalities.find({}, {"name": 1, "canton": 1}):
        found = counts.get(municipality["_id"], {})
        canton = municipality.get("canton")
        totals = by_canton.setdefault(canton, {"total": 0, "without_main": 0})
        totals["total"] += 1
        if not found.get("main"):
            totals["without_main"] += 1
            without.append({"municipality": municipality["name"], "canton": canton,
                            "fallback": found.get("fallback", 0)})

    without.sort(key=lambda item: (-item["fallback"], item["municipality"]))
    return {
        "total": sum(totals["total"] for totals in by_canton.values()),
        "without_main": len(without),
        "by_canton": by_canton,
        "items": without[:limit],
    }


def import_info(db: Database) -> dict[str, Any]:
    """Return the OSM data date, the Overpass fetch date and the load time (each may be None)."""
    info = db.meta.find_one({"_id": "amenities"}, {"_id": 0}) or {}
    return {key: info.get(key) for key in ("osm_base", "fetched_at", "loaded_at")}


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
