from backend.data_import.fetch_osm import assign_municipalities
from backend.data_import.municipalities import CantonIndex, MunicipalityIndex, relation_to_geometry


def way(role, *points):
    return {"type": "way", "role": role, "geometry": [{"lon": x, "lat": y} for x, y in points]}


def square(x0, y0, x1, y1):
    return way("outer", (x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))


def relation(rel_id, name, *members, bfs=None):
    tags = {"name": name}
    if bfs is not None:
        tags["swisstopo:BFS_NUMMER"] = str(bfs)
    return {"type": "relation", "id": rel_id, "tags": tags, "members": list(members)}


def canton(code, *members):
    return {"type": "relation", "id": 900, "tags": {"ISO3166-2": f"CH-{code}"}, "members": list(members)}


# A 0..10 square drawn from two open ways, with a 4..6 enclave cut out.
TOWN = relation(
    1, "Town",
    way("outer", (0, 0), (10, 0), (10, 10)),
    way("outer", (10, 10), (0, 10), (0, 0)),
    way("inner", (4, 4), (6, 4), (6, 6), (4, 6), (4, 4)),
    bfs=101,
)
ENCLAVE = relation(2, "Enclave", square(4, 4, 6, 6), bfs=102)
# Two cantons side by side: A covers x 0..10, B covers x 10..20.
CANTONS = CantonIndex([canton("AA", square(0, 0, 10, 10)), canton("BB", square(10, 0, 20, 10))])


def test_open_outer_ways_are_joined_and_inner_rings_cut_out():
    geometry = relation_to_geometry(TOWN)
    assert geometry.area == 100 - 4


def test_relation_without_closed_ring_has_no_geometry():
    assert relation_to_geometry(relation(3, "Broken", way("outer", (0, 0), (1, 1)), bfs=103)) is None


def test_lookup_finds_the_containing_municipality():
    index = MunicipalityIndex([TOWN, ENCLAVE, TOWN])  # duplicates come from neighbouring cantons

    assert len(index) == 2
    assert index.lookup(1, 1)["name"] == "Town"
    assert index.lookup(5, 5) == {"bfs": 102, "name": "Enclave", "canton": None}
    assert index.lookup(20, 20) is None


def test_municipalities_without_bfs_number_are_foreign_and_skipped():
    foreign = relation(4, "Ausland", square(20, 20, 30, 30))
    index = MunicipalityIndex([TOWN, foreign])

    assert len(index) == 1
    assert index.lookup(25, 25) is None


def test_canton_comes_from_an_inner_point_of_the_municipality():
    # Mostly in BB, with its edge touching AA's border: assigned to BB.
    border_town = relation(5, "Border", square(10, 2, 14, 6), bfs=105)
    index = MunicipalityIndex([border_town, ENCLAVE], CANTONS)

    assert index.municipalities() == [
        {"bfs": 102, "name": "Enclave", "canton": "AA"},
        {"bfs": 105, "name": "Border", "canton": "BB"},
    ]


def test_non_swiss_canton_relations_are_ignored():
    assert len(CantonIndex([canton("AA", square(0, 0, 1, 1)), {**canton("XX", square(0, 0, 1, 1)), "tags": {"ISO3166-2": "DE-BW"}}])) == 1


def test_assign_municipalities_sets_name_and_bfs():
    features = [
        {"geometry": {"coordinates": [1, 1]}, "properties": {}},
        {"geometry": {"coordinates": [20, 20]}, "properties": {}},
    ]
    assign_municipalities(features, MunicipalityIndex([TOWN]))

    assert [f["properties"]["municipality"] for f in features] == ["Town", None]
    assert [f["properties"]["municipality_bfs"] for f in features] == [101, None]


def test_null_points_from_overpass_are_skipped():
    member = square(0, 0, 10, 10)
    member["geometry"].insert(2, None)
    assert relation_to_geometry(relation(6, "Gappy", member, bfs=106)) is None  # ring no longer closes
    assert relation_to_geometry(relation(7, "Empty", {"type": "way", "role": "outer", "geometry": None}, bfs=107)) is None
