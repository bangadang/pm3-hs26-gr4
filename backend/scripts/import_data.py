"""Import OSM Overpass JSON into MongoDB.

Usage: python -m backend.scripts.import_data data/osm-output.json

Which OSM tags count as "amenities we care about" lives in
backend.data_loader.ACCEPTED_TAGS — this script is just the pipeline:
read JSON → normalise → bulk-upsert.
"""

import argparse
import json
import logging
from pathlib import Path

from pymongo import MongoClient, ReplaceOne

from backend.data_loader import to_document

log = logging.getLogger(__name__)


def import_file(path: Path | str, uri: str, database_name: str) -> int:
    """Import matching OSM nodes from an Overpass JSON file into MongoDB."""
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
    log.info("Imported %d nodes.", import_file(args.input, args.uri, args.database))


if __name__ == "__main__":
    main()
