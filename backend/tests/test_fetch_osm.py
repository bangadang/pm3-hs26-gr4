from backend.data_import.fetch_osm import SELECTORS, build_query, element_to_feature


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
