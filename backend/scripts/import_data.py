"""Import OSM Overpass JSON into MongoDB.

Usage: python -m backend.scripts.import_data data/osm-output.json

Reads MONGO_URI / MONGO_DB_NAME from the environment (override with --uri / --database).
Works the same against local MongoDB and MongoDB Atlas.
"""

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any

from pymongo import MongoClient

log = logging.getLogger(__name__)


def to_document(element: dict[str, Any]) -> dict[str, Any] | None:
    """Convert an Overpass element to a MongoDB document, or None if not a drinking_water node."""
    if element.get("type") != "node" or not element.get("lat") or not element.get("lon"):
        return None

    tags = element.get("tags", {})
    if tags.get("amenity") != "drinking_water":
        return None

    # Same document shape as backend/data_import/load_to_mongo.py and
    # app.models.amenity.build_amenity_doc, which is what the API queries.
    return {
        "osm_id": element["id"],
        "type": element["type"],
        "amenity": tags["amenity"],
        "name": tags.get("name"),
        "canton": tags.get("addr:state"),
        "location": {"type": "Point", "coordinates": [element["lon"], element["lat"]]},
        "tags": tags,
    }


def import_file(path: Path | str, uri: str, database_name: str) -> int:
    """Import drinking-water nodes from an Overpass JSON file into MongoDB."""
    with Path(path).open(encoding="utf-8") as source:
        elements = json.load(source).get("elements", [])

    documents = [doc for element in elements if (doc := to_document(element))]
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        collection = client[database_name]["amenities"]
        collection.create_index([("location", "2dsphere")])
        collection.create_index("amenity")
        collection.create_index([("canton", 1), ("amenity", 1)])
        for document in documents:
            collection.replace_one({"osm_id": document["osm_id"]}, document, upsert=True)

    return len(documents)


def main() -> None:
    """Parse CLI arguments and run the import."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--uri", default=os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm"))
    parser.add_argument("--database", default=os.environ.get("MONGO_DB_NAME", "osm"))
    args = parser.parse_args()
    log.info("Imported %d drinking-water nodes.", import_file(args.input, args.uri, args.database))


if __name__ == "__main__":
    main()
