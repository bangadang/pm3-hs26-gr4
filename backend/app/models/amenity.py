"""Lightweight schema helpers for amenity documents.

MongoDB is schemaless, but we keep a single place that documents and
validates the expected shape, used by the data import job.
"""

from typing import Any

REQUIRED_FIELDS = {"osm_id", "type", "amenity", "location"}


def build_amenity_doc(
    osm_id: int,
    osm_type: str,
    amenity: str,
    lon: float,
    lat: float,
    name: str | None = None,
    canton: str | None = None,
    tags: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct a MongoDB amenity document from raw OSM data."""
    return {
        "osm_id": osm_id,
        "type": osm_type,  # "node" | "way"
        "amenity": amenity,
        "name": name,
        "canton": canton,
        "location": {"type": "Point", "coordinates": [lon, lat]},
        "tags": tags or {},
    }


def is_valid(doc: dict[str, Any]) -> bool:
    """Return True if doc contains all required fields."""
    return REQUIRED_FIELDS.issubset(doc.keys())
