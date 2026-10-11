"""Import OSM Overpass JSON into MongoDB.

Usage: python -m backend.scripts.import_data data/osm-output.json
"""

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from pymongo import MongoClient, ReplaceOne

log = logging.getLogger(__name__)


def to_document(element: dict[str, Any]) -> dict[str, Any] | None:
    """Convert an Overpass element to a MongoDB document, or None if not a drinking_water node."""
    if element.get("type") != "node" or not element.get("lat") or not element.get("lon"):
        return None

    tags = element.get("tags", {})
    if tags.get("amenity") != "drinking_water":
        return None

    return {
        "osm_id": element["id"],
        "amenity": tags["amenity"],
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


def import_file(path: Path | str, uri: str, database_name: str) -> int:
    """Import drinking-water nodes from an Overpass JSON file into MongoDB."""
    with Path(path).open(encoding="utf-8") as source:
        elements = json.load(source).get("elements", [])

    documents = [doc for element in elements if (doc := to_document(element))]
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        collection = client[database_name]["amenities"]
        collection.create_index([("geometry", "2dsphere")])
        collection.create_index("amenity")
        if documents:
            # One round-trip instead of N — matters when writing to a remote
            # Atlas cluster where per-doc latency dominates.
            operations = [
                ReplaceOne({"osm_id": doc["osm_id"]}, doc, upsert=True)
                for doc in documents
            ]
            collection.bulk_write(operations, ordered=False)

    return len(documents)


def main() -> None:
    """Parse CLI arguments and run the import."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--uri", default="mongodb://localhost:27017")
    parser.add_argument("--database", default="osm_drinking_water")
    args = parser.parse_args()
    log.info("Imported %d drinking-water nodes.", import_file(args.input, args.uri, args.database))


if __name__ == "__main__":
    main()
