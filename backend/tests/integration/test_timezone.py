"""TIMESTAMPTZ values must reach Python on every OS (M3.2 CI finding on windows-latest).

DuckDB converts TIMESTAMPTZ to Python ``datetime`` with ``zoneinfo`` in the session time
zone (the OS zone by default: ``Asia/Jakarta`` on the user's laptop). Windows ships no IANA
database, so ``zoneinfo`` needs the ``tzdata`` package; without it every query returning a
timestamp fails with "Time zone ... is not available to Python's zoneinfo".
"""

from __future__ import annotations

import zoneinfo
from datetime import datetime

import duckdb
import pytest


@pytest.mark.parametrize("zone", ["Asia/Jakarta", "Etc/UTC", "UTC"])
def test_zoneinfo_works_from_tzdata_alone(zone: str) -> None:
    zoneinfo.reset_tzpath(to=[])  # ignore any system tz database, as on Windows
    try:
        zoneinfo.ZoneInfo.clear_cache()
        assert zoneinfo.ZoneInfo(zone).key == zone
    finally:
        zoneinfo.reset_tzpath()
        zoneinfo.ZoneInfo.clear_cache()


def test_duckdb_returns_timestamptz_in_jakarta() -> None:
    con = duckdb.connect()
    try:
        con.execute("SET TimeZone = 'Asia/Jakarta'")
        value = con.execute("SELECT TIMESTAMPTZ '2026-12-11 00:00:00+00'").fetchone()
    finally:
        con.close()
    assert value is not None and isinstance(value[0], datetime)
    assert value[0].utcoffset() is not None and value[0].hour == 7
