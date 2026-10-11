"""Download the Switzerland OSM extract from Geofabrik if not already present."""

import logging
import os
import sys

import requests
from tqdm import tqdm

log = logging.getLogger(__name__)

GEOFABRIK_URL = os.environ.get(
    "GEOFABRIK_URL",
    "https://download.geofabrik.de/europe/switzerland-latest.osm.pbf",
)
OUTPUT_PATH = os.environ.get("PBF_PATH", "/data/switzerland-latest.osm.pbf")


def download(url: str, dest: str) -> None:
    """Download url to dest, skipping if the file already exists."""
    if os.path.exists(dest):
        log.info("%s already exists, skipping download.", dest)
        return

    os.makedirs(os.path.dirname(dest), exist_ok=True)
    log.info("Downloading %s -> %s", url, dest)

    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        with open(dest, "wb") as f, tqdm(total=total, unit="B", unit_scale=True) as bar:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
                bar.update(len(chunk))

    log.info("Download complete.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        download(GEOFABRIK_URL, OUTPUT_PATH)
    except requests.RequestException as exc:
        log.error("Download failed: %s", exc)
        sys.exit(1)
