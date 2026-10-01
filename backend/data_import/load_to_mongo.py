"""Bulk-load the extracted amenities JSONL file into MongoDB and create indexes."""

import json
import logging
import os
from typing import Any

from pymongo import ASCENDING, GEOSPHERE, MongoClient

log = logging.getLogger(__name__)

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm")
MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "osm")
INPUT_PATH = os.environ.get("EXTRACTED_JSON_PATH", "/data/amenities.jsonl")
BATCH_SIZE = 5000


def to_document(raw: dict[str, Any]) -> dict[str, Any]:
    """Transform a flat JSONL record into a MongoDB amenity document."""
    return {
        "osm_id": raw["osm_id"],
        "type": raw["type"],
        "amenity": raw["amenity"],
        "name": raw.get("name"),
        "canton": raw.get("canton"),  # populate via reverse-geocoding step if needed
        "location": {"type": "Point", "coordinates": [raw["lon"], raw["lat"]]},
        "tags": raw.get("tags", {}),
    }


def load() -> None:
    """Clear the amenities collection, bulk-load from JSONL, and create indexes."""
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB_NAME]
    collection = db.amenities

    log.info("Clearing existing collection...")
    collection.delete_many({})

    batch: list[dict[str, Any]] = []
    total = 0
    with open(INPUT_PATH) as f:
        for line in f:
            batch.append(to_document(json.loads(line)))
            if len(batch) >= BATCH_SIZE:
                collection.insert_many(batch)
                total += len(batch)
                batch = []
    if batch:
        collection.insert_many(batch)
        total += len(batch)

    log.info("Inserted %d documents.", total)

    log.info("Creating indexes...")
    collection.create_index([("location", GEOSPHERE)])
    collection.create_index([("amenity", ASCENDING)])
    collection.create_index([("canton", ASCENDING), ("amenity", ASCENDING)])
    log.info("Done.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    load()
