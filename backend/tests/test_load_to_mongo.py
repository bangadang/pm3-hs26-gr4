import gzip
import shutil
from pathlib import Path

import pytest
from pymongo import MongoClient

from backend.data_import.load_to_mongo import feature_to_document, load, read_features

SAMPLE = Path(__file__).parent / "fixtures" / "sample_amenities.geojson"


def test_feature_to_document_maps_fields():
    feature = read_features(SAMPLE)[0]
    doc = feature_to_document(feature, load_id=7)
    assert doc["location"] == {"type": "Point", "coordinates": [8.5417, 47.3769]}
    assert (doc["osm_id"], doc["type"], doc["amenity"], doc["category"]) == (101, "node", "drinking_water", "main")
    assert doc["load_id"] == 7
    assert doc["schema_version"] == 1
    assert doc["municipality"] == feature["properties"].get("municipality")


def test_invalid_features_are_rejected():
    assert feature_to_document(read_features(SAMPLE)[-1], 1) is None


def test_invalid_and_out_of_range_coordinates_are_rejected():
    feature = read_features(SAMPLE)[0]
    for coordinates in ([None, 47.3], [float("nan"), 47.3], [181, 47.3], [8.5]):
        invalid = {**feature, "geometry": {"type": "Point", "coordinates": coordinates}}
        assert feature_to_document(invalid, 1) is None


def test_features_outside_switzerland_are_rejected():
    feature = read_features(SAMPLE)[0]
    outside = {**feature, "geometry": {"type": "Point", "coordinates": [12.0, 50.0]}}
    assert feature_to_document(outside, 1) is None


def test_features_without_canton_are_kept_for_counting():
    feature = read_features(SAMPLE)[0]
    feature["properties"] = {**feature["properties"], "canton": None}
    assert feature_to_document(feature, 1)["canton"] is None


def test_read_features_handles_gzip(tmp_path):
    gz = tmp_path / "s.geojson.gz"
    with SAMPLE.open("rb") as src, gzip.open(gz, "wb") as dst:
        shutil.copyfileobj(src, dst)
    assert len(read_features(gz)) == len(read_features(SAMPLE))


@pytest.fixture
def clean_db(mongo_container):
    name = "osm_loader_test"
    with MongoClient(mongo_container) as client:
        client.drop_database(name)
    yield name
    with MongoClient(mongo_container) as client:
        client.drop_database(name)


@pytest.mark.integration
def test_load_inserts_valid_features_and_creates_indexes(mongo_container, clean_db):
    result = load(SAMPLE, mongo_container, clean_db)
    assert result["loaded"] == 4 and result["skipped"] == 1
    with MongoClient(mongo_container) as client:
        collection = client[clean_db].amenities
        assert collection.count_documents({}) == 4
        assert collection.count_documents({"category": "fallback"}) == 2
        indexes = set(collection.index_information())
    assert {
        "location_2dsphere",
        "amenity_1",
        "category_1",
        "canton_1_amenity_1",
    } <= indexes


@pytest.mark.integration
def test_load_counts_discarded_features_and_missing_canton(mongo_container, clean_db, tmp_path, caplog):
    import json

    features = read_features(SAMPLE)
    features[0]["properties"]["canton"] = None
    features.extend([
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [12.0, 50.0]},
            "properties": {"osm_id": 201, "osm_type": "node", "amenity": "cafe"},
        },
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float("nan"), 47.3]},
            "properties": {"osm_id": 202, "osm_type": "node", "amenity": "cafe"},
        },
    ])
    snapshot = tmp_path / "snapshot.geojson"
    snapshot.write_text(json.dumps({"features": features}), encoding="utf-8")

    result = load(snapshot, mongo_container, clean_db)

    assert result["loaded"] == 4
    assert result["skipped"] == 3
    assert result["invalid_coordinates"] == 2
    assert result["outside_switzerland"] == 1
    assert result["missing_canton"] == 1
    assert "Loaded 1 POIs without a canton." in caplog.text


@pytest.mark.integration
def test_load_records_osm_date_and_load_time(mongo_container, clean_db, tmp_path):
    import json

    snapshot = tmp_path / "snapshot.geojson"
    snapshot.write_text(
        json.dumps({
            "metadata": {"osm_base": "2026-10-11T19:00:00Z", "fetched_at": "2026-11-26T09:00:00+00:00"},
            "features": read_features(SAMPLE),
        }),
        encoding="utf-8",
    )
    load(snapshot, mongo_container, clean_db)

    with MongoClient(mongo_container) as client:
        info = client[clean_db].meta.find_one({"_id": "amenities"})
    assert info["osm_base"] == "2026-10-11T19:00:00Z"
    assert info["fetched_at"] == "2026-11-26T09:00:00+00:00"
    assert info["loaded_at"]


@pytest.mark.integration
def test_load_replaces_the_municipality_list(mongo_container, clean_db, tmp_path):
    import json

    def snapshot(municipalities):
        path = tmp_path / "snapshot.geojson"
        path.write_text(json.dumps({"metadata": {"municipalities": municipalities},
                                    "features": read_features(SAMPLE)}), encoding="utf-8")
        return path

    load(snapshot([{"bfs": 261, "name": "Zürich", "canton": "ZH"},
                   {"bfs": 351, "name": "Bern", "canton": "BE"}]), mongo_container, clean_db)
    result = load(snapshot([{"bfs": 261, "name": "Zürich", "canton": "ZH"}]), mongo_container, clean_db)
    assert result["municipalities"] == 1
    with MongoClient(mongo_container) as client:
        assert [(m["_id"], m["canton"]) for m in client[clean_db].municipalities.find()] == [(261, "ZH")]

    # A snapshot without a list leaves the collection alone.
    load(SAMPLE, mongo_container, clean_db)
    with MongoClient(mongo_container) as client:
        assert client[clean_db].municipalities.count_documents({}) == 1


@pytest.mark.integration
def test_load_without_metadata_records_only_load_time(mongo_container, clean_db):
    load(SAMPLE, mongo_container, clean_db)

    with MongoClient(mongo_container) as client:
        info = client[clean_db].meta.find_one({"_id": "amenities"})
    assert info["osm_base"] is None
    assert info["fetched_at"] is None
    assert info["loaded_at"]


@pytest.mark.integration
def test_load_is_idempotent(mongo_container, clean_db):
    load(SAMPLE, mongo_container, clean_db)
    second = load(SAMPLE, mongo_container, clean_db)
    assert second["new"] == 0 and second["pruned"] == 0
    with MongoClient(mongo_container) as client:
        assert client[clean_db].amenities.count_documents({}) == 4


@pytest.mark.integration
def test_load_prunes_documents_missing_from_new_snapshot(mongo_container, clean_db):
    with MongoClient(mongo_container) as client:
        client[clean_db].amenities.insert_one({"osm_id": 999, "type": "node", "amenity": "cafe", "load_id": 1})
    result = load(SAMPLE, mongo_container, clean_db)
    assert result["pruned"] == 1
    with MongoClient(mongo_container) as client:
        assert client[clean_db].amenities.count_documents({"osm_id": 999}) == 0
