"""Query-parameter validators shared across routes."""

import math
import re
from collections.abc import Mapping

# Allowlist pattern: letters, digits, underscore, hyphen. 1-64 characters.
# Covers amenity type names ("drinking_water") and canton codes ("ZH") while
# rejecting arbitrarily long or oddly encoded payloads.
_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def is_safe_identifier(value: str | None) -> bool:
    """Return True if value is None or matches the safe-identifier pattern."""
    return value is None or bool(_SAFE_IDENTIFIER.match(value))


DEFAULT_RADIUS_M = 2000
MAX_RADIUS_M = 50_000


def _parse_float(args: Mapping[str, str], name: str, low: float, high: float) -> float:
    """Return args[name] as a finite float within [low, high], else raise ValueError."""
    raw = args.get(name)
    if raw is None:
        raise ValueError(f"{name} is required")
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a number") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be between {low:g} and {high:g}")
    return value


def parse_nearest_args(args: Mapping[str, str]) -> tuple[float, float, float]:
    """Return (lat, lon, radius_m) from query args, or raise ValueError with a message."""
    lat = _parse_float(args, "lat", -90, 90)
    lon = _parse_float(args, "lon", -180, 180)
    radius = DEFAULT_RADIUS_M
    if "radius" in args:
        radius = _parse_float(args, "radius", 1, MAX_RADIUS_M)
    return lat, lon, radius
