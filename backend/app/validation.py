"""Query-parameter validators shared across routes."""

import re

# Allowlist pattern: letters, digits, underscore, hyphen. 1-64 characters.
# Covers amenity type names ("drinking_water") and canton codes ("ZH") while
# rejecting arbitrarily long or oddly encoded payloads.
_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def is_safe_identifier(value: str | None) -> bool:
    """Return True if value is None or matches the safe-identifier pattern."""
    return value is None or bool(_SAFE_IDENTIFIER.match(value))
