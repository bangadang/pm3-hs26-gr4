"""Load the GeoJSON amenity snapshot into MongoDB and create indexes.

Works the same against local MongoDB and Atlas; the target comes from
MONGO_URI / MONGO_DB_NAME. Idempotent: documents are upserted by (type, osm_id)
and anything left over from an older load is pruned at the end.

Usage: python -m backend.data_import.load_to_mongo [snapshot.geojson[.gz]]
"""

import gzip
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

from pymongo import ASCENDING, GEOSPHERE, MongoClient, ReplaceOne

log = logging.getLogger(__name__)

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm")
MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "osm")
DEFAULT_INPUT = os.environ.get("AMENITY_SNAPSHOT_PATH", "data/amenities.geojson.gz")
BATCH_SIZE = 5000
SCHEMA_VERSION = 1


def read_features(path: Path | str) -> list[dict[str, Any]]:
    """Read features from a .geojson or .geojson.gz FeatureCollection."""
    path = Path(path)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as source:
        return json.load(source).get("features", [])


def feature_to_document(feature: dict[str, Any], load_id: int) -> dict[str, Any] | None:
    """Transform a GeoJSON feature into an amenity document, or None if invalid."""
    geometry = feature.get("geometry") or {}
    props = feature.get("properties") or {}
    coordinates = geometry.get("coordinates")
    if geometry.get("type") != "Point" or not coordinates or len(coordinates) != 2:
        return None
    if not all(props.get(key) is not None for key in ("osm_id", "osm_type", "amenity")):
        return None

    return {
        "osm_id": props["osm_id"],
        "type": props["osm_type"],
        "amenity": props["amenity"],
        "category": props.get("category"),
        "name": props.get("name"),
        "canton": props.get("canton"),
        "location": {"type": "Point", "coordinates": coordinates},
        "tags": props.get("tags", {}),
        "schema_version": SCHEMA_VERSION,
        "load_id": load_id,
    }


def create_indexes(collection) -> None:
    """Create the indexes the app relies on (the unique one also speeds up upserts)."""
    collection.create_index([("type", ASCENDING), ("osm_id", ASCENDING)], unique=True)
    collection.create_index([("location", GEOSPHERE)])
    collection.create_index([("amenity", ASCENDING)])
    collection.create_index([("category", ASCENDING)])
    collection.create_index([("canton", ASCENDING), ("amenity", ASCENDING)])


def load(path: Path | str, uri: str = MONGO_URI, db_name: str = MONGO_DB_NAME) -> dict[str, int]:
    """Upsert the snapshot into the amenities collection and prune stale documents."""
    load_id = int(time.time())
    features = read_features(path)
    documents = [doc for feature in features if (doc := feature_to_document(feature, load_id))]
    skipped = len(features) - len(documents)
    if skipped:
        log.warning("Skipped %d invalid features.", skipped)

    with MongoClient(uri, serverSelectionTimeoutMS=10000) as client:
        collection = client[db_name].amenities
        try:
            if db_name not in client.list_database_names():
                log.info("Database '%s' does not exist yet; it is created by this load.", db_name)
        except Exception as exc:  # listing may be restricted for the DB user
            log.info("Could not check whether database '%s' exists: %s", db_name, exc)
        create_indexes(collection)  # creates database and collection on first use

        upserted = modified = 0
        for start in range(0, len(documents), BATCH_SIZE):
            batch = documents[start : start + BATCH_SIZE]
            result = collection.bulk_write(
                [ReplaceOne({"type": d["type"], "osm_id": d["osm_id"]}, d, upsert=True) for d in batch],
                ordered=False,
            )
            upserted += result.upserted_count
            modified += result.modified_count

        # $ne also matches documents without load_id, i.e. data from the old loaders.
        pruned = collection.delete_many({"load_id": {"$ne": load_id}}).deleted_count

        size_mb = 0.0
        try:
            size_mb = client[db_name].command("collStats", "amenities")["storageSize"] / 1e6
        except Exception as exc:  # collStats may be restricted on shared tiers
            log.info("Could not read collection stats: %s", exc)

    log.info(
        "Loaded %d documents (%d new, %d updated), pruned %d stale. Storage: %.1f MB.",
        len(documents), upserted, modified, pruned, size_mb,
    )
    return {"loaded": len(documents), "new": upserted, "updated": modified, "pruned": pruned, "skipped": skipped}


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    load(path)


if __name__ == "__main__":
    main()
