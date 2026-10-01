"""Download the Switzerland OSM extract from Geofabrik if not already present."""

import os
import sys

import requests
from tqdm import tqdm

GEOFABRIK_URL = os.environ.get(
    "GEOFABRIK_URL",
    "https://download.geofabrik.de/europe/switzerland-latest.osm.pbf",
)
OUTPUT_PATH = os.environ.get("PBF_PATH", "/data/switzerland-latest.osm.pbf")


def download(url: str, dest: str) -> None:
    if os.path.exists(dest):
        print(f"[download_data] {dest} already exists, skipping download.")
        return

    os.makedirs(os.path.dirname(dest), exist_ok=True)
    print(f"[download_data] Downloading {url} -> {dest}")

    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        with open(dest, "wb") as f, tqdm(total=total, unit="B", unit_scale=True) as bar:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
                bar.update(len(chunk))

    print("[download_data] Done.")


if __name__ == "__main__":
    try:
        download(GEOFABRIK_URL, OUTPUT_PATH)
    except requests.RequestException as exc:
        print(f"[download_data] ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
