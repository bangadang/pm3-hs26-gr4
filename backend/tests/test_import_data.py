from pathlib import Path

import pytest
from pymongo import MongoClient

from backend.scripts.import_data import import_file, to_document

SAMPLE = Path(__file__).parent / "fixtures" / "sample_overpass.json"


def test_to_document_maps_drinking_water_node():
    document = to_document(
        {
            "type": "node",
            "id": 42,
            "lat": 47.37,
            "lon": 8.54,
            "tags": {
                "amenity": "drinking_water",
                "name": "Test Fountain",
                "addr:city": "Zurich",
            },
        }
    )

    assert document["location"]["coordinates"] == [8.54, 47.37]
    assert document["type"] == "node"
    assert document["name"] == "Test Fountain"
    assert document["tags"]["addr:city"] == "Zurich"


def test_to_document_ignores_other_nodes():
    assert to_document({"type": "node", "id": 1, "lat": 1, "lon": 1, "tags": {}}) is None


@pytest.mark.integration
def test_import_file_inserts_only_drinking_water_nodes(mongo_container):
    db_name = "osm_import_test"
    inserted = import_file(SAMPLE, mongo_container, db_name)

    assert inserted == 2
    with MongoClient(mongo_container) as client:
        docs = list(client[db_name]["amenities"].find({}, {"_id": 0}))

    osm_ids = {doc["osm_id"] for doc in docs}
    assert osm_ids == {101, 102}
    assert all(doc["amenity"] == "drinking_water" for doc in docs)
    # Clean up for the next test.
    with MongoClient(mongo_container) as client:
        client.drop_database(db_name)


@pytest.mark.integration
def test_import_file_is_idempotent(mongo_container):
    db_name = "osm_import_idempotency"
    first = import_file(SAMPLE, mongo_container, db_name)
    second = import_file(SAMPLE, mongo_container, db_name)

    assert first == second == 2
    with MongoClient(mongo_container) as client:
        count = client[db_name]["amenities"].count_documents({})
        client.drop_database(db_name)

    assert count == 2


@pytest.mark.integration
def test_import_file_creates_indexes(mongo_container):
    db_name = "osm_import_indexes"
    import_file(SAMPLE, mongo_container, db_name)

    with MongoClient(mongo_container) as client:
        indexes = client[db_name]["amenities"].index_information()
        client.drop_database(db_name)

    index_keys = {name for name in indexes if name != "_id_"}
    assert "location_2dsphere" in index_keys
    assert "amenity_1" in index_keys
