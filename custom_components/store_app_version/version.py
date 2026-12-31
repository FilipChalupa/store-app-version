"""Version comparison helpers.

Store APIs occasionally serve stale responses (the iTunes Lookup API is
backed by CDN nodes that can lag behind for hours), which would make the
sensor jump back to an older version and fire "new version" automations
twice. These helpers let the coordinator recognise such regressions.
Kept free of Home Assistant imports so they can be unit-tested directly.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

_NUMERIC_VERSION = re.compile(r"^\d+(\.\d+)*$")


def parse_version(version: str | None) -> tuple[int, ...] | None:
    """Parse a dotted numeric version (``1.0.15``) into a comparable tuple.

    Returns ``None`` for anything that is not purely dotted-numeric
    (``Varies with device``, ``2.1.0-beta``, ...), so such values are
    never treated as a regression.
    """
    if not isinstance(version, str):
        return None
    version = version.strip()
    if not _NUMERIC_VERSION.match(version):
        return None
    parts = [int(part) for part in version.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def is_older(candidate: str | None, reference: str | None) -> bool:
    """Return True when ``candidate`` is a strictly older version than ``reference``.

    Unparseable versions on either side never count as older.
    """
    parsed_candidate = parse_version(candidate)
    parsed_reference = parse_version(reference)
    if parsed_candidate is None or parsed_reference is None:
        return False
    return parsed_candidate < parsed_reference


class RegressionGuard:
    """Decide whether a fetched version that is older than the accepted one is stale.

    An older version is ignored until it has been returned continuously for
    ``grace``; after that it is treated as a genuine rollback (or as a fix
    of an earlier mis-detected version) and accepted.
    """

    def __init__(self, grace: timedelta) -> None:
        self.grace = grace
        self.stale_version: str | None = None
        self.stale_since: datetime | None = None

    def should_ignore(self, candidate: str | None, accepted: str | None, now: datetime) -> bool:
        if not is_older(candidate, accepted):
            self.reset()
            return False
        if candidate != self.stale_version or self.stale_since is None:
            self.stale_version = candidate
            self.stale_since = now
        if now - self.stale_since >= self.grace:
            self.reset()
            return False
        return True

    def reset(self) -> None:
        self.stale_version = None
        self.stale_since = None
