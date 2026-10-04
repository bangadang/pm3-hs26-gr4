"""OSM-to-MongoDB document normalisation.

Keeps the "which OSM tags we care about" list in one place so adding a new
amenity type (e.g. toilets, rest areas) is a one-line config change rather
than editing a filter function. Shared by `backend/scripts/import_data.py`
and any future importer.

The stored `amenity` field uses the normalised name below (NOT the raw OSM
tag), so the Flask API's `type=` filter continues to work with these values.
"""

from typing import Any

# (tag_key, tag_value, normalised_name)
# Primary targets (actual drinking-water sources) first; fallbacks after.
ACCEPTED_TAGS: list[tuple[str, str, str]] = [
    # Primary: real drinking-water sources
    ("amenity", "drinking_water", "drinking_water"),
    ("amenity", "water_point", "water_point"),
    # Fallbacks: places where you can get water or a drink
    ("amenity", "restaurant", "restaurant"),
    ("amenity", "cafe", "cafe"),
    ("amenity", "pub", "pub"),
    ("amenity", "biergarten", "biergarten"),
    ("shop", "supermarket", "supermarket"),
]


def classify(tags: dict[str, str]) -> str | None:
    """Return the normalised amenity name if tags match a configured type."""
    for key, value, name in ACCEPTED_TAGS:
        if tags.get(key) == value:
            return name
    return None


def to_document(element: dict[str, Any]) -> dict[str, Any] | None:
    """Convert an Overpass element to a MongoDB document, or None if it doesn't match."""
    if element.get("type") != "node":
        return None
    if element.get("lat") is None or element.get("lon") is None:
        return None

    tags = element.get("tags", {})
    amenity = classify(tags)
    if amenity is None:
        return None

    return {
        "osm_id": element["id"],
        "amenity": amenity,
        "geometry": {"type": "Point", "coordinates": [element["lon"], element["lat"]]},
        "properties": {
            "name": tags.get("name"),
            "addr_city": tags.get("addr:city"),
            "canton": tags.get("addr:state"),
            "wheelchair": tags.get("wheelchair"),
            "seasonal": tags.get("seasonal"),
            "source": tags.get("source"),
        },
    }
