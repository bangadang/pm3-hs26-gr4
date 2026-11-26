"""Assign amenity points to Swiss municipalities using OSM boundaries.

OSM has almost no addr:city tags on drinking water, so the municipality is
derived from the location: fetch_osm downloads the municipality boundaries
(boundary=administrative, admin_level=8) once per canton, and every point is
looked up with a point-in-polygon test. Only the municipality name ends up in
the snapshot; the boundaries themselves stay in the (untracked) fetch cache.

Needs shapely, which is a dev dependency: only the fetch uses it, not the app.
"""

from typing import Any

from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union


def build_boundary_query(canton: str) -> str:
    """Overpass QL for the municipality boundaries touching one canton, with geometry."""
    return (
        "[out:json][timeout:180];\n"
        f'area["ISO3166-2"="CH-{canton}"]->.a;\n'
        'rel(area.a)["boundary"="administrative"]["admin_level"="8"];\n'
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


class MunicipalityIndex:
    """Spatial index over municipality polygons: point -> municipality name."""

    def __init__(self, relations: list[dict[str, Any]]):
        self.names: list[str] = []
        geometries: list[BaseGeometry] = []
        seen: set[int] = set()
        for relation in relations:
            # The same relation is returned for every canton it touches.
            name = relation.get("tags", {}).get("name")
            if relation.get("id") in seen or not name:
                continue
            seen.add(relation.get("id"))
            geometry = relation_to_geometry(relation)
            if geometry is not None:
                self.names.append(name)
                geometries.append(geometry)
        self.geometries = geometries
        self.tree = STRtree(geometries)

    def __len__(self) -> int:
        return len(self.names)

    def lookup(self, lon: float, lat: float) -> str | None:
        """Return the name of the municipality containing the point, or None."""
        hits = self.tree.query(Point(lon, lat), predicate="within")
        return self.names[int(hits[0])] if len(hits) else None
