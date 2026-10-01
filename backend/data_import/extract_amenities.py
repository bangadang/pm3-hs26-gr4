"""Extract amenity=* nodes/ways from the .osm.pbf file using pyosmium.

Only elements tagged with `amenity` are kept, which is far cheaper than
loading the entire planet/country file into memory.
"""

import json
import logging
import os

import osmium

log = logging.getLogger(__name__)

PBF_PATH = os.environ.get("PBF_PATH", "/data/switzerland-latest.osm.pbf")
OUTPUT_PATH = os.environ.get("EXTRACTED_JSON_PATH", "/data/amenities.jsonl")


class AmenityHandler(osmium.SimpleHandler):
    """pyosmium handler that writes amenity-tagged elements to a JSONL file."""

    def __init__(self, out_file):
        """Initialise the handler with an open output file."""
        super().__init__()
        self.out_file = out_file
        self.count = 0

    def _write(self, osm_id, osm_type, tags, lon, lat):
        """Serialize one OSM element as a JSON line if it carries an amenity tag."""
        amenity = tags.get("amenity")
        if not amenity:
            return
        doc = {
            "osm_id": osm_id,
            "type": osm_type,
            "amenity": amenity,
            "name": tags.get("name"),
            "lon": lon,
            "lat": lat,
            "tags": dict(tags),
        }
        self.out_file.write(json.dumps(doc) + "\n")
        self.count += 1

    def node(self, n):
        """Handle OSM node elements."""
        if n.location.valid():
            self._write(n.id, "node", n.tags, n.location.lon, n.location.lat)

    def way(self, w):
        """Handle OSM way elements using their first valid node as a representative point."""
        for node_ref in w.nodes:
            if node_ref.location.valid():
                self._write(w.id, "way", w.tags, node_ref.location.lon, node_ref.location.lat)
                break


def main():
    """Extract amenities from PBF_PATH and write them to OUTPUT_PATH."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with open(OUTPUT_PATH, "w") as out_file:
        handler = AmenityHandler(out_file)
        handler.apply_file(PBF_PATH, locations=True)
    log.info("Extracted %d amenities -> %s", handler.count, OUTPUT_PATH)


if __name__ == "__main__":
    main()
