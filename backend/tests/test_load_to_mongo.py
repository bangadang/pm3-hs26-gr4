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


def test_invalid_features_are_rejected():
    assert feature_to_document(read_features(SAMPLE)[-1], 1) is None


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
    assert {"location_2dsphere", "amenity_1", "category_1"} <= indexes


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
