"""Assign amenity points to Swiss municipalities using OSM boundaries.

OSM has almost no addr:city tags on drinking water, so the municipality is
derived from the location: fetch_osm downloads the municipality boundaries
(boundary=administrative, admin_level=8) once per canton, and every point is
looked up with a point-in-polygon test. Only Swiss municipalities are used:
those with a swisstopo:BFS_NUMMER tag (the boundary queries also return the
neighbouring countries' municipalities along the border).

The canton of each municipality comes from the canton boundaries
(admin_level=4): the canton containing an inner point of the municipality.
The per-canton boundary queries cannot tell this on their own, because each
also returns the municipalities of the neighbouring cantons.

Only names, BFS numbers and cantons end up in the snapshot; the boundaries
themselves stay in the (untracked) fetch cache.

Needs shapely, which is a dev dependency: only the fetch uses it, not the app.
"""

from typing import Any

from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union

BFS_TAG = "swisstopo:BFS_NUMMER"


def build_boundary_query(canton: str) -> str:
    """Overpass QL for the municipality boundaries touching one canton, with geometry."""
    return (
        "[out:json][timeout:180];\n"
        f'area["ISO3166-2"="CH-{canton}"]->.a;\n'
        'rel(area.a)["boundary"="administrative"]["admin_level"="8"];\n'
        "out geom;"
    )


def build_canton_query() -> str:
    """Overpass QL for the 26 canton boundaries, with geometry."""
    return (
        "[out:json][timeout:300];\n"
        'rel["boundary"="administrative"]["admin_level"="4"]["ISO3166-2"~"^CH-"];\n'
        "out geom;"
    )


def _member_lines(relation: dict[str, Any], roles: set[str]) -> list[LineString]:
    """Way members with the given roles, as line strings."""
    lines = []
    for member in relation.get("members", []):
        if member.get("type") != "way" or member.get("role", "") not in roles:
            continue
        # Overpass sends null for member nodes it cannot resolve; split the way there.
        segment: list[tuple[float, float]] = []
        for point in member.get("geometry") or []:
            if point is None:
                if len(segment) >= 2:
                    lines.append(LineString(segment))
                segment = []
            else:
                segment.append((point["lon"], point["lat"]))
        if len(segment) >= 2:
            lines.append(LineString(segment))
    return lines


def relation_to_geometry(relation: dict[str, Any]) -> BaseGeometry | None:
    """Turn a boundary relation with `out geom` members into a (multi)polygon.

    Outer ways are joined into rings with polygonize; inner rings (enclaves of
    another municipality) are cut out. Returns None if no closed ring results.
    """
    outer = unary_union(list(polygonize(_member_lines(relation, {"outer", ""}))))
    if outer.is_empty:
        return None
    inner_lines = _member_lines(relation, {"inner"})
    if inner_lines:
        outer = outer.difference(unary_union(list(polygonize(inner_lines))))
    return None if outer.is_empty else outer


class _PolygonIndex:
    """Spatial index over polygons, each with an attached record."""

    def __init__(self, entries: list[tuple[dict[str, Any], BaseGeometry]]):
        self.records = [record for record, _ in entries]
        self.geometries = [geometry for _, geometry in entries]
        self.tree = STRtree(self.geometries)

    def __len__(self) -> int:
        return len(self.records)

    def lookup_point(self, point: Point) -> dict[str, Any] | None:
        hits = self.tree.query(point, predicate="within")
        return self.records[int(hits[0])] if len(hits) else None


class CantonIndex(_PolygonIndex):
    """Point -> canton code ("ZH"), from the admin_level=4 relations."""

    def __init__(self, relations: list[dict[str, Any]]):
        entries = []
        for relation in relations:
            code = relation.get("tags", {}).get("ISO3166-2", "")
            if not code.startswith("CH-"):
                continue
            geometry = relation_to_geometry(relation)
            if geometry is not None:
                entries.append(({"canton": code[3:]}, geometry))
        super().__init__(entries)

    def canton_of(self, geometry: BaseGeometry) -> str | None:
        """Canton containing an inner point of the geometry."""
        record = self.lookup_point(geometry.representative_point())
        return record["canton"] if record else None


class MunicipalityIndex(_PolygonIndex):
    """Point -> Swiss municipality {bfs, name, canton}."""

    def __init__(self, relations: list[dict[str, Any]], cantons: CantonIndex | None = None):
        entries = []
        seen: set[int] = set()
        for relation in relations:
            tags = relation.get("tags", {})
            bfs = tags.get(BFS_TAG, "")
            name = tags.get("name")
            # The same relation is returned for every canton it touches.
            if not bfs.isdigit() or not name or relation.get("id") in seen:
                continue
            seen.add(relation.get("id"))
            geometry = relation_to_geometry(relation)
            if geometry is None:
                continue
            canton = cantons.canton_of(geometry) if cantons else None
            entries.append(({"bfs": int(bfs), "name": name, "canton": canton}, geometry))
        super().__init__(entries)

    def lookup(self, lon: float, lat: float) -> dict[str, Any] | None:
        """Return {bfs, name, canton} of the municipality containing the point, or None."""
        return self.lookup_point(Point(lon, lat))

    def municipalities(self) -> list[dict[str, Any]]:
        """All indexed municipalities, sorted by BFS number."""
        return sorted(self.records, key=lambda record: record["bfs"])
