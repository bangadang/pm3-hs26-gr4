import gzip
import json

from backend.data_import import fetch_osm
from backend.data_import.fetch_osm import SELECTORS, build_query, element_to_feature, write_snapshot


def test_node_becomes_point_feature():
    feature = element_to_feature(
        {"type": "node", "id": 1, "lat": 47.37, "lon": 8.54,
         "tags": {"amenity": "drinking_water", "name": "F", "phone": "x"}},
        "ZH",
    )
    assert feature["geometry"]["coordinates"] == [8.54, 47.37]
    props = feature["properties"]
    assert props["amenity"] == "drinking_water"
    assert props["category"] == "main"
    assert props["canton"] == "ZH"
    assert props["tags"] == {"name": "F"}


def test_way_uses_center_and_supermarket_is_mapped():
    feature = element_to_feature(
        {"type": "way", "id": 2, "center": {"lat": 46.9, "lon": 7.4}, "tags": {"shop": "supermarket"}},
        "BE",
    )
    assert feature["geometry"]["coordinates"] == [7.4, 46.9]
    assert feature["properties"]["osm_type"] == "way"
    assert feature["properties"]["amenity"] == "supermarket"
    assert feature["properties"]["category"] == "fallback"


def test_unwanted_or_pointless_elements_are_skipped():
    assert element_to_feature({"type": "node", "id": 3, "lat": 1, "lon": 1, "tags": {"amenity": "bench"}}, "ZH") is None
    assert element_to_feature({"type": "way", "id": 4, "tags": {"amenity": "cafe"}}, "ZH") is None


def test_one_query_per_amenity_type():
    assert ("shop", "supermarket") in SELECTORS
    assert len(SELECTORS) == 7
    query = build_query("ZH", "amenity", "cafe")
    assert 'CH-ZH' in query and '["amenity"="cafe"]' in query
    assert "|" not in query


def test_snapshot_records_the_osm_date(tmp_path):
    path = tmp_path / "snapshot.geojson.gz"
    write_snapshot([], path, {"osm_base": None, "fetched_at": "2026-11-26T09:00:00+00:00"})

    with gzip.open(path, "rt", encoding="utf-8") as source:
        collection = json.load(source)
    assert collection["metadata"] == {"osm_base": None, "fetched_at": "2026-11-26T09:00:00+00:00"}
    assert collection["features"] == []


def test_fetch_all_keeps_the_oldest_dates(monkeypatch):
    dates = iter(["2026-10-11T19:05:00Z", "2026-10-11T19:00:00Z"] + [None] * 20)
    monkeypatch.setattr(
        fetch_osm, "cached_query",
        lambda *args: {"osm_base": next(dates), "fetched_at": "2026-11-26T09:05:00+00:00", "elements": []},
    )
    monkeypatch.setattr(
        fetch_osm, "cached_cantons", lambda: {"osm_base": None, "fetched_at": None, "elements": []}
    )
    monkeypatch.setattr(
        fetch_osm, "cached_boundaries",
        lambda canton: {"osm_base": None, "fetched_at": "2026-11-26T09:00:00+00:00", "elements": []},
    )

    features, failed, metadata = fetch_osm.fetch_all(["ZH", "BE"])

    assert (features, failed) == ([], [])
    assert metadata == {
        "osm_base": "2026-10-11T19:00:00Z",
        "fetched_at": "2026-11-26T09:00:00+00:00",
        "municipalities": [],
    }


def test_osm_date_rejects_replication_sequence_numbers():
    assert fetch_osm.osm_date("2026-10-11T19:00:00Z") == "2026-10-11T19:00:00Z"
    assert fetch_osm.osm_date("118747") is None
    assert fetch_osm.osm_date(None) is None


def test_old_cache_files_without_a_date_still_load(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_osm, "CACHE_DIR", tmp_path)
    (tmp_path / "ZH_amenity_cafe.json").write_text(json.dumps([{"id": 1}]), encoding="utf-8")

    result = fetch_osm.cached_query("ZH", "amenity", "cafe")

    assert result["osm_base"] is None
    assert result["elements"] == [{"id": 1}]
    assert result["fetched_at"]  # taken from the file's modification time
