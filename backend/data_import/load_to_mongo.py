"""Load the GeoJSON amenity snapshot into MongoDB and create indexes.

Works the same against local MongoDB and Atlas; the target comes from
MONGO_URI / MONGO_DB_NAME. Idempotent: documents are upserted by (type, osm_id)
and anything left over from an older load is pruned at the end.

Usage: python -m backend.data_import.load_to_mongo [snapshot.geojson[.gz]]
"""

import gzip
import json
import logging
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pymongo import ASCENDING, GEOSPHERE, MongoClient, ReplaceOne

log = logging.getLogger(__name__)

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/osm")
MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "osm")
DEFAULT_INPUT = os.environ.get("AMENITY_SNAPSHOT_PATH", "data/amenities.geojson.gz")
BATCH_SIZE = 5000
SCHEMA_VERSION = 1
# Conservative geographic bounds around Switzerland, in GeoJSON order (lon/lat).
# Overpass fetches are canton-scoped; this guard also rejects corrupt snapshots.
SWITZERLAND_BOUNDS = (5.9, 45.7, 10.6, 47.9)


def read_collection(path: Path | str) -> dict[str, Any]:
    """Read a .geojson or .geojson.gz FeatureCollection."""
    path = Path(path)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as source:
        return json.load(source)


def read_features(path: Path | str) -> list[dict[str, Any]]:
    """Read features from a .geojson or .geojson.gz FeatureCollection."""
    return read_collection(path).get("features", [])


def _valid_coordinates(coordinates: Any) -> bool:
    """Return whether coordinates are a finite, in-range GeoJSON lon/lat pair."""
    if not isinstance(coordinates, (list, tuple)) or len(coordinates) != 2:
        return False
    lon, lat = coordinates
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in coordinates):
        return False
    if not all(math.isfinite(value) for value in coordinates):
        return False
    return -180 <= lon <= 180 and -90 <= lat <= 90


def _inside_switzerland(coordinates: list[float] | tuple[float, float]) -> bool:
    """Check whether a point falls within Switzerland's conservative bounds."""
    lon, lat = coordinates
    min_lon, min_lat, max_lon, max_lat = SWITZERLAND_BOUNDS
    return min_lon <= lon <= max_lon and min_lat <= lat <= max_lat


def feature_to_document(feature: dict[str, Any], load_id: int) -> dict[str, Any] | None:
    """Transform a GeoJSON feature into an amenity document, or None if invalid."""
    geometry = feature.get("geometry") or {}
    props = feature.get("properties") or {}
    coordinates = geometry.get("coordinates")
    if geometry.get("type") != "Point" or not _valid_coordinates(coordinates):
        return None
    if not _inside_switzerland(coordinates):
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
        "municipality": props.get("municipality"),
        "municipality_bfs": props.get("municipality_bfs"),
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
    collection.create_index([("municipality", ASCENDING), ("amenity", ASCENDING)])
    collection.create_index([("municipality_bfs", ASCENDING), ("category", ASCENDING)])


def load(path: Path | str, uri: str = MONGO_URI, db_name: str = MONGO_DB_NAME) -> dict[str, int]:
    """Upsert the snapshot into the amenities collection and prune stale documents."""
    load_id = time.time_ns()
    collection_data = read_collection(path)
    features = collection_data.get("features", [])
    # Snapshots written before the metadata member existed have no dates.
    metadata = collection_data.get("metadata") or {}
    documents: list[dict[str, Any]] = []
    invalid_coordinates = outside_switzerland = missing_canton = skipped = 0
    for feature in features:
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates")
        if geometry.get("type") != "Point" or not _valid_coordinates(coordinates):
            invalid_coordinates += 1
            skipped += 1
            continue
        if not _inside_switzerland(coordinates):
            outside_switzerland += 1
            skipped += 1
            continue
        document = feature_to_document(feature, load_id)
        if document is None:
            skipped += 1
            continue
        documents.append(document)
        if not document.get("canton"):
            missing_canton += 1

    if invalid_coordinates:
        log.warning("Discarded %d features with invalid coordinates.", invalid_coordinates)
    if outside_switzerland:
        log.warning("Discarded %d features outside Switzerland.", outside_switzerland)
    if missing_canton:
        log.warning("Loaded %d POIs without a canton.", missing_canton)
    if skipped and not (invalid_coordinates or outside_switzerland):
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

        municipalities = load_municipalities(client[db_name], metadata.get("municipalities"), load_id)

        # One document describing the current data, shown as "Datenstand" on /statistik.
        client[db_name].meta.replace_one(
            {"_id": "amenities"},
            {
                "osm_base": metadata.get("osm_base"),
                "fetched_at": metadata.get("fetched_at"),
                "loaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            },
            upsert=True,
        )

        size_mb = 0.0
        try:
            size_mb = client[db_name].command("collStats", "amenities")["storageSize"] / 1e6
        except Exception as exc:  # collStats may be restricted on shared tiers
            log.info("Could not read collection stats: %s", exc)

    log.info(
        "Loaded %d documents (%d new, %d updated), pruned %d stale. "
        "Skipped %d total (%d invalid coordinates, %d outside Switzerland); "
        "%d without canton. %d municipalities. Storage: %.1f MB.",
        len(documents), upserted, modified, pruned, skipped, invalid_coordinates,
        outside_switzerland, missing_canton, municipalities, size_mb,
    )
    return {
        "loaded": len(documents),
        "new": upserted,
        "updated": modified,
        "pruned": pruned,
        "skipped": skipped,
        "invalid_coordinates": invalid_coordinates,
        "outside_switzerland": outside_switzerland,
        "missing_canton": missing_canton,
        "municipalities": municipalities,
    }


def load_municipalities(db, municipalities: list[dict[str, Any]] | None, load_id: int) -> int:
    """Replace the municipalities collection (_id = BFS number) with the snapshot's list.

    Snapshots without a list (written before it existed) leave the collection alone,
    so an old snapshot never wipes it.
    """
    if not municipalities:
        return 0
    collection = db.municipalities
    collection.bulk_write(
        [
            ReplaceOne(
                {"_id": m["bfs"]},
                {"name": m["name"], "canton": m.get("canton"), "load_id": load_id},
                upsert=True,
            )
            for m in municipalities
        ],
        ordered=False,
    )
    collection.delete_many({"load_id": {"$ne": load_id}})
    return len(municipalities)


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    load(path)


if __name__ == "__main__":
    main()
