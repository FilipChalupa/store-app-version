"""Tests for version regression detection."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from version import RegressionGuard, is_older, parse_version


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1.0.15", (1, 0, 15)),
        (" 19.42.1 ", (19, 42, 1)),
        ("2", (2,)),
        ("1.2.0", (1, 2)),
        ("1.0", (1,)),
        ("Varies with device", None),
        ("2.1.0-beta", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_version(value: str | None, expected: tuple[int, ...] | None) -> None:
    assert parse_version(value) == expected


@pytest.mark.parametrize(
    ("candidate", "reference", "expected"),
    [
        ("1.0.14", "1.0.15", True),
        ("1.0.9", "1.0.10", True),
        ("1.9", "1.10", True),
        ("1.0.15", "1.0.15", False),
        ("1.0", "1.0.0", False),
        ("1.0.16", "1.0.15", False),
        ("2.0", "1.99.99", False),
        ("Varies with device", "1.0.15", False),
        ("1.0.14", "Varies with device", False),
        ("1.0.14", None, False),
        (None, "1.0.15", False),
    ],
)
def test_is_older(candidate: str | None, reference: str | None, expected: bool) -> None:
    assert is_older(candidate, reference) is expected


def test_regression_guard_ignores_stale_then_accepts_after_grace() -> None:
    guard = RegressionGuard(timedelta(hours=24))
    start = datetime(2026, 12, 31, 17, 49, tzinfo=UTC)

    assert guard.should_ignore("1.0.14", "1.0.15", start) is True
    assert guard.stale_version == "1.0.14"
    assert guard.should_ignore("1.0.14", "1.0.15", start + timedelta(hours=23)) is True
    assert guard.should_ignore("1.0.14", "1.0.15", start + timedelta(hours=24)) is False
    assert guard.stale_version is None


def test_regression_guard_resets_when_store_recovers() -> None:
    guard = RegressionGuard(timedelta(hours=24))
    start = datetime(2026, 12, 31, 17, 49, tzinfo=UTC)

    assert guard.should_ignore("1.0.14", "1.0.15", start) is True
    assert guard.should_ignore("1.0.15", "1.0.15", start + timedelta(hours=1)) is False
    assert guard.stale_version is None
    # A later stale response starts a fresh grace period.
    assert guard.should_ignore("1.0.14", "1.0.15", start + timedelta(hours=30)) is True


def test_regression_guard_never_ignores_newer_or_unparseable() -> None:
    guard = RegressionGuard(timedelta(hours=24))
    now = datetime(2026, 12, 31, tzinfo=UTC)

    assert guard.should_ignore("1.0.16", "1.0.15", now) is False
    assert guard.should_ignore("Varies with device", "1.0.15", now) is False
    assert guard.should_ignore("1.0.14", None, now) is False
