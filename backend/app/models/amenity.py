"""Lightweight schema helpers for amenity documents.

MongoDB is schemaless, but we keep a single place that documents and
validates the expected shape, used by the data import job.
"""

REQUIRED_FIELDS = {"osm_id", "type", "amenity", "location"}


def build_amenity_doc(osm_id, osm_type, amenity, lon, lat, name=None, canton=None, tags=None):
    return {
        "osm_id": osm_id,
        "type": osm_type,  # "node" | "way"
        "amenity": amenity,
        "name": name,
        "canton": canton,
        "location": {"type": "Point", "coordinates": [lon, lat]},
        "tags": tags or {},
    }


def is_valid(doc: dict) -> bool:
    return REQUIRED_FIELDS.issubset(doc.keys())
