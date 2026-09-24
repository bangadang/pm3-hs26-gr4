"""Import OSM Overpass JSON into MongoDB.

Usage: python -m backend.scripts.import_data data/osm-output.json
"""

import argparse
import json
from pathlib import Path

from pymongo import MongoClient


def to_document(element):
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


def import_file(path, uri, database_name):
    with Path(path).open(encoding="utf-8") as source:
        elements = json.load(source).get("elements", [])

    documents = [document for element in elements if (document := to_document(element))]
    with MongoClient(uri) as client:
        collection = client[database_name]["amenities"]
        collection.create_index([("geometry", "2dsphere")])
        collection.create_index("amenity")
        for document in documents:
            collection.replace_one({"osm_id": document["osm_id"]}, document, upsert=True)

    return len(documents)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--uri", default="mongodb://localhost:27017")
    parser.add_argument("--database", default="osm_drinking_water")
    args = parser.parse_args()
    print(f"Imported {import_file(args.input, args.uri, args.database)} drinking-water nodes.")


if __name__ == "__main__":
    main()
