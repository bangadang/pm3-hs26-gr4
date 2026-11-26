"""Fetch the wanted amenities for all Swiss cantons from Overpass.

Run rarely (a refresh), not at deploy time. Writes a gzipped GeoJSON snapshot
that is committed to the repo and loaded by load_to_mongo.py.

One small query is sent per canton and per amenity type and the results are
joined afterwards: a single query for all POI types is slow and tends to time
out on the public Overpass instance. Every request carries a User-Agent that
says who we are and what the data is used for, as the Overpass usage policy
asks.

Municipality boundaries are fetched per canton as well, plus the canton
boundaries once; every point gets the name and BFS number of the municipality
it lies in, and the snapshot lists all Swiss municipalities with their canton
(see municipalities.py).

Usage: python -m backend.data_import.fetch_osm [output_path]
"""

import gzip
import json
import logging
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from .amenity_types import FALLBACK_TYPES, MAIN_TYPES, classify, trim_tags
from .municipalities import CantonIndex, MunicipalityIndex, build_boundary_query, build_canton_query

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
    "fallback amenities plus municipality and canton boundaries, ~210 queries per refresh; "
    "https://github.com/bangadang/pm3-hs26-gr4)"
)
DEFAULT_OUTPUT = Path("data/amenities.geojson.gz")
PAUSE_SECONDS = 2
ISO_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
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


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def osm_date(value: Any) -> str | None:
    """Return value if it is an ISO 8601 timestamp, else None.

    overpass-api.de reports timestamp_osm_base as a date; overpass.osm.ch reports
    a replication sequence number ("118747"), which cannot be turned into a date.
    """
    return value if isinstance(value, str) and ISO_TIMESTAMP.match(value) else None


def query_overpass(query: str) -> dict[str, Any]:
    """POST a query, retrying with backoff on rate limits and timeouts.

    Returns {"osm_base": <OSM data date or None>, "fetched_at": <now>, "elements": [...]}.
    """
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
        body = response.json()
        return {
            "osm_base": osm_date(body.get("osm3s", {}).get("timestamp_osm_base")),
            "fetched_at": _iso_now(),
            "elements": body.get("elements", []),
        }
    return {"osm_base": None, "fetched_at": _iso_now(), "elements": []}


def cached_query(canton: str, key: str, value: str) -> dict[str, Any]:
    """Return {"osm_base", "fetched_at", "elements"} for one canton/type, cached."""
    return _cached(f"{canton}_{key}_{value}", build_query(canton, key, value))


def cached_boundaries(canton: str) -> dict[str, Any]:
    """Return {"osm_base", "fetched_at", "elements"} with one canton's municipality boundaries."""
    return _cached(f"{canton}_boundaries", build_boundary_query(canton))


def cached_cantons() -> dict[str, Any]:
    """Return {"osm_base", "fetched_at", "elements"} with the 26 canton boundaries."""
    return _cached("CH_cantons", build_canton_query())


def _cached(name: str, query: str) -> dict[str, Any]:
    """Run an Overpass query once and keep the answer in CACHE_DIR/<name>.json."""
    path = CACHE_DIR / f"{name}.json"
    if path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        # Older cache files hold only the element list, or lack fetched_at;
        # the file's modification time is when it was fetched.
        if isinstance(cached, list):
            cached = {"elements": cached}
        modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        return {
            "osm_base": osm_date(cached.get("osm_base")),
            "fetched_at": cached.get("fetched_at") or modified.isoformat(timespec="seconds"),
            "elements": cached.get("elements", []),
        }
    result = query_overpass(query)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result), encoding="utf-8")
    time.sleep(PAUSE_SECONDS)
    return result


def fetch_all(
    cantons: tuple[str, ...] | list[str] = CANTONS,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Fetch every canton and type separately.

    Returns (features, failed queries, metadata). metadata holds the oldest
    osm_base (OSM data date, if the server reports one) and the oldest
    fetched_at of all answers, so the snapshot is at least as fresh as those,
    plus the list of Swiss municipalities ({bfs, name, canton}).
    """
    features: dict[tuple[str, int], dict[str, Any]] = {}
    failed: list[str] = []
    osm_dates: list[str] = []
    fetch_dates: list[str] = []

    def note_dates(result: dict[str, Any]) -> None:
        if result.get("osm_base"):
            osm_dates.append(result["osm_base"])
        if result.get("fetched_at"):
            fetch_dates.append(result["fetched_at"])

    boundaries: list[dict[str, Any]] = []
    canton_boundaries: list[dict[str, Any]] = []
    try:
        result = cached_cantons()
        canton_boundaries = result["elements"]
        note_dates(result)
    except requests.RequestException as exc:
        log.error("canton boundaries failed: %s", exc)
        failed.append("CH/cantons")
    for canton in cantons:
        found = 0
        try:
            result = cached_boundaries(canton)
            boundaries.extend(result["elements"])
            note_dates(result)
        except requests.RequestException as exc:
            log.error("%s boundaries failed: %s", canton, exc)
            failed.append(f"{canton}/boundaries")
        for key, value in SELECTORS:
            try:
                result = cached_query(canton, key, value)
            except requests.RequestException as exc:
                log.error("%s %s=%s failed: %s", canton, key, value, exc)
                failed.append(f"{canton}/{key}={value}")
                continue
            note_dates(result)
            for element in result["elements"]:
                feature = element_to_feature(element, canton)
                if feature:
                    props = feature["properties"]
                    features[(props["osm_type"], props["osm_id"])] = feature
                    found += 1
        log.info("%s: %d features", canton, found)
    index = MunicipalityIndex(boundaries, CantonIndex(canton_boundaries))
    assign_municipalities(list(features.values()), index)
    # ISO 8601 UTC strings sort chronologically. Mixed "Z"/"+00:00" suffixes
    # don't matter: the date and time part comes first.
    metadata = {
        "osm_base": min(osm_dates, default=None),
        "fetched_at": min(fetch_dates, default=None),
        "municipalities": index.municipalities(),
    }
    return list(features.values()), failed, metadata


def assign_municipalities(features: list[dict[str, Any]], index: MunicipalityIndex) -> None:
    """Set properties.municipality and municipality_bfs from the location (None if outside all)."""
    missing = 0
    for feature in features:
        lon, lat = feature["geometry"]["coordinates"]
        municipality = index.lookup(lon, lat)
        feature["properties"]["municipality"] = municipality["name"] if municipality else None
        feature["properties"]["municipality_bfs"] = municipality["bfs"] if municipality else None
        missing += municipality is None
    without_canton = sum(1 for record in index.municipalities() if not record["canton"])
    log.info("%d Swiss municipalities (%d without canton); %d of %d points outside all of them",
             len(index), without_canton, missing, len(features))


def write_snapshot(
    features: list[dict[str, Any]], path: Path, metadata: dict[str, Any] | None = None
) -> None:
    """Write features as a gzipped GeoJSON FeatureCollection.

    The dates (osm_base, fetched_at) and the municipality list go into a top-level "metadata" member, which GeoJSON
    allows as a foreign member and the loader copies into MongoDB.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    collection = {
        "type": "FeatureCollection",
        "metadata": metadata or {"osm_base": None, "fetched_at": None, "municipalities": []},
        "features": features,
    }
    with gzip.open(path, "wt", encoding="utf-8") as out:
        json.dump(collection, out, ensure_ascii=False, separators=(",", ":"))


def main(argv: list[str] | None = None) -> None:
    """Fetch all cantons and write the snapshot."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = sys.argv[1:] if argv is None else argv
    output = Path(args[0]) if args else DEFAULT_OUTPUT

    features, failed, metadata = fetch_all()
    if failed:
        log.error(
            "%d queries failed (%s). Not writing the snapshot; run again to continue "
            "from the cache.",
            len(failed), ", ".join(failed),
        )
        sys.exit(1)
    write_snapshot(features, output, metadata)

    by_type = Counter(f["properties"]["amenity"] for f in features)
    log.info("Wrote %d features to %s (%.1f MB)", len(features), output, output.stat().st_size / 1e6)
    log.info("OSM data as of %s, fetched from %s", metadata["osm_base"] or "unknown",
             metadata["fetched_at"] or "unknown")
    for amenity, count in by_type.most_common():
        log.info("  %-14s %d", amenity, count)


if __name__ == "__main__":
    main()
