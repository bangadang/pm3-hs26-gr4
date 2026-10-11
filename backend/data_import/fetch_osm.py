"""Fetch the wanted amenities for all Swiss cantons from Overpass.

Run rarely (a refresh), not at deploy time. Writes a gzipped GeoJSON snapshot
that is committed to the repo and loaded by load_to_mongo.py.

One small query is sent per canton and per amenity type and the results are
joined afterwards: a single query for all POI types is slow and tends to time
out on the public Overpass instance. Every request carries a User-Agent that
says who we are and what the data is used for, as the Overpass usage policy
asks.

Usage: python -m backend.data_import.fetch_osm [output_path]
"""

import gzip
import json
import logging
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import requests

from .amenity_types import FALLBACK_TYPES, MAIN_TYPES, classify, trim_tags

log = logging.getLogger(__name__)

# Tried in turn, so a failing server is replaced by the next one on each retry.
# The Swiss community instance only serves Switzerland and is usually much
# faster and calmer than the main one; override with OVERPASS_URL (comma-separated).
OVERPASS_URLS = tuple(
    os.environ.get(
        "OVERPASS_URL",
        "https://overpass.osm.ch/api/interpreter,https://overpass-api.de/api/interpreter",
    ).split(",")
)
USER_AGENT = (
    "pm3-hs26-gr4-drinking-water-finder/1.0 "
    "(ZHAW PM3 student project; one-off snapshot of Swiss drinking water and "
    "fallback amenities, ~180 small queries per refresh; "
    "https://github.com/bangadang/pm3-hs26-gr4)"
)
DEFAULT_OUTPUT = Path("data/amenities.geojson.gz")
PAUSE_SECONDS = 2
MAX_ATTEMPTS = 5
CACHE_DIR = Path(os.environ.get("FETCH_CACHE_DIR", "data/.fetch_cache"))

CANTONS = (
    "AG AI AR BE BL BS FR GE GL GR JU LU NE NW OW SG SH SO SZ TG TI UR VD VS ZG ZH"
).split()


# One selector per query: (OSM key, value).
SELECTORS = tuple(
    [("amenity", value) for value in sorted((MAIN_TYPES | FALLBACK_TYPES) - {"supermarket"})]
    + [("shop", "supermarket")]
)


def build_query(canton: str, key: str, value: str) -> str:
    """Overpass QL for one amenity type inside one canton's boundary."""
    return (
        "[out:json][timeout:120];\n"
        f'area["ISO3166-2"="CH-{canton}"]->.a;\n'
        f'nwr(area.a)["{key}"="{value}"];\n'
        "out center tags;"
    )


def element_to_feature(element: dict[str, Any], canton: str) -> dict[str, Any] | None:
    """Convert an Overpass element to a GeoJSON Point feature, or None if unwanted."""
    tags = element.get("tags", {})
    classified = classify(tags)
    if classified is None:
        return None

    # Nodes carry lat/lon; ways and relations carry a "center" (out center).
    point = element if "lat" in element else element.get("center", {})
    if "lat" not in point or "lon" not in point:
        return None

    amenity, category = classified
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [point["lon"], point["lat"]]},
        "properties": {
            "osm_id": element["id"],
            "osm_type": element["type"],
            "amenity": amenity,
            "category": category,
            "canton": canton,
            "name": tags.get("name"),
            "tags": trim_tags(tags),
        },
    }


def query_overpass(query: str) -> list[dict[str, Any]]:
    """POST a query, retrying with backoff on rate limits and timeouts."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        url = OVERPASS_URLS[(attempt - 1) % len(OVERPASS_URLS)]
        response = requests.post(
            url,
            data={"data": query},
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=240,
        )
        if response.status_code in (429, 502, 503, 504) and attempt < MAX_ATTEMPTS:
            wait = 30 * attempt
            log.warning("%s returned %s, retrying in %ds", url, response.status_code, wait)
            time.sleep(wait)
            continue
        response.raise_for_status()
        return response.json().get("elements", [])
    return []


def cached_query(canton: str, key: str, value: str) -> list[dict[str, Any]]:
    """Return the elements for one canton/type, from the cache if already fetched."""
    path = CACHE_DIR / f"{canton}_{key}_{value}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    elements = query_overpass(build_query(canton, key, value))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(elements), encoding="utf-8")
    time.sleep(PAUSE_SECONDS)
    return elements


def fetch_all(
    cantons: tuple[str, ...] | list[str] = CANTONS,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Fetch every canton and type separately; return (features, failed queries)."""
    features: dict[tuple[str, int], dict[str, Any]] = {}
    failed: list[str] = []
    for canton in cantons:
        found = 0
        for key, value in SELECTORS:
            try:
                elements = cached_query(canton, key, value)
            except requests.RequestException as exc:
                log.error("%s %s=%s failed: %s", canton, key, value, exc)
                failed.append(f"{canton}/{key}={value}")
                continue
            for element in elements:
                feature = element_to_feature(element, canton)
                if feature:
                    props = feature["properties"]
                    features[(props["osm_type"], props["osm_id"])] = feature
                    found += 1
        log.info("%s: %d features", canton, found)
    return list(features.values()), failed


def write_snapshot(features: list[dict[str, Any]], path: Path) -> None:
    """Write features as a gzipped GeoJSON FeatureCollection."""
    path.parent.mkdir(parents=True, exist_ok=True)
    collection = {"type": "FeatureCollection", "features": features}
    with gzip.open(path, "wt", encoding="utf-8") as out:
        json.dump(collection, out, ensure_ascii=False, separators=(",", ":"))


def main(argv: list[str] | None = None) -> None:
    """Fetch all cantons and write the snapshot."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = sys.argv[1:] if argv is None else argv
    output = Path(args[0]) if args else DEFAULT_OUTPUT

    features, failed = fetch_all()
    if failed:
        log.error(
            "%d queries failed (%s). Not writing the snapshot; run again to continue "
            "from the cache.",
            len(failed), ", ".join(failed),
        )
        sys.exit(1)
    write_snapshot(features, output)

    by_type = Counter(f["properties"]["amenity"] for f in features)
    log.info("Wrote %d features to %s (%.1f MB)", len(features), output, output.stat().st_size / 1e6)
    for amenity, count in by_type.most_common():
        log.info("  %-14s %d", amenity, count)


if __name__ == "__main__":
    main()
