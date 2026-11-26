from backend.data_import.fetch_osm import assign_municipalities
from backend.data_import.municipalities import MunicipalityIndex, relation_to_geometry


def way(role, *points):
    return {"type": "way", "role": role, "geometry": [{"lon": x, "lat": y} for x, y in points]}


def relation(rel_id, name, *members):
    return {"type": "relation", "id": rel_id, "tags": {"name": name}, "members": list(members)}


# A 0..10 square drawn from two open ways, with a 4..6 enclave cut out.
TOWN = relation(
    1, "Town",
    way("outer", (0, 0), (10, 0), (10, 10)),
    way("outer", (10, 10), (0, 10), (0, 0)),
    way("inner", (4, 4), (6, 4), (6, 6), (4, 6), (4, 4)),
)
ENCLAVE = relation(2, "Enclave", way("outer", (4, 4), (6, 4), (6, 6), (4, 6), (4, 4)))


def test_open_outer_ways_are_joined_and_inner_rings_cut_out():
    geometry = relation_to_geometry(TOWN)
    assert geometry.area == 100 - 4


def test_relation_without_closed_ring_has_no_geometry():
    assert relation_to_geometry(relation(3, "Broken", way("outer", (0, 0), (1, 1)))) is None


def test_lookup_finds_the_containing_municipality():
    index = MunicipalityIndex([TOWN, ENCLAVE, TOWN])  # duplicates come from neighbouring cantons

    assert len(index) == 2
    assert index.lookup(1, 1) == "Town"
    assert index.lookup(5, 5) == "Enclave"
    assert index.lookup(20, 20) is None


def test_assign_municipalities_sets_the_property():
    features = [
        {"geometry": {"coordinates": [1, 1]}, "properties": {}},
        {"geometry": {"coordinates": [20, 20]}, "properties": {}},
    ]
    assign_municipalities(features, MunicipalityIndex([TOWN]))

    assert [f["properties"]["municipality"] for f in features] == ["Town", None]


def test_null_points_from_overpass_are_skipped():
    member = way("outer", (0, 0), (10, 0), (10, 10), (0, 10), (0, 0))
    member["geometry"].insert(2, None)
    assert relation_to_geometry(relation(4, "Gappy", member)) is None  # ring no longer closes
    assert relation_to_geometry(relation(5, "Empty", {"type": "way", "role": "outer", "geometry": None})) is None
