"""Run a real dbt build on a small made-up CSV and check the marts exactly."""

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import pytest
from scripts.run_set_level import load_records

from experimentguard.setformation import form_sets
from made_up_csv import ARMS, CSV_NAME, write_csv

TRANSFORM = Path(__file__).resolve().parents[1] / "transform"


@pytest.fixture(scope="module")
def marts(tmp_path_factory):
    """Build a copy of the dbt project and connect to its new database."""
    root = tmp_path_factory.mktemp("dbt")
    # The real database and the raw data are never copied or opened.
    shutil.copytree(
        TRANSFORM,
        root / "transform",
        ignore=shutil.ignore_patterns("target", "logs", "*.duckdb*"),
    )
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    write_csv(raw / CSV_NAME)

    done = subprocess.run(
        [sys.executable, "-m", "dbt.cli.main", "build", "--profiles-dir", "."],
        cwd=root / "transform",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert done.returncode == 0, done.stdout + done.stderr

    path = root / "transform" / "experimentguard.duckdb"
    with duckdb.connect(str(path), read_only=True) as con:
        yield con


def test_fct_tests_has_the_expected_rows(marts):
    rows = marts.execute(
        "SELECT test_id, n_arms, total_impressions, in_flagged_window, "
        "arm_design, first_created_at FROM fct_tests"
    ).fetchall()

    tie = datetime(2013, 3, 1, 9, 0, 0, 125_000)
    assert sorted(rows) == [
        ("10", 3, 3040, False, "multi_arm", tie),
        ("9", 2, 2050, False, "two_arm", tie),
        ("first-after", 2, 1850, False, "two_arm", datetime(2014, 1, 11)),
        (
            "last-before",
            2,
            2550,
            False,
            "two_arm",
            datetime(2013, 6, 24, 10, 0, 0, 750_000),
        ),
        (
            "last-inside",
            2,
            2900,
            True,
            "two_arm",
            datetime(2014, 1, 10, 12, 0, 0, 250_000),
        ),
        (
            "straddle",
            2,
            2300,
            True,
            "two_arm",
            datetime(2013, 6, 24, 23, 59, 59, 500_000),
        ),
    ]


def test_fct_arms_keeps_every_arm_with_its_own_counts(marts):
    rows = marts.execute(
        "SELECT package_id, test_id, impressions, clicks FROM fct_arms "
        "ORDER BY package_id"
    ).fetchall()

    assert rows == [
        (package_id, test_id, impressions, clicks)
        for package_id, test_id, _, impressions, clicks in ARMS
    ]


def test_marts_reach_the_right_segments_in_order(marts):
    records = load_records(marts)

    assert {r.test_id: r.arm_counts for r in records} == {
        "10": (980, 1020, 1040),
        "9": (1000, 1050),
        "straddle": (1200, 1100),
        "last-before": (1300, 1250),
        "last-inside": (1500, 1400),
        "first-after": (900, 950),
    }
    # Too few tests for a set of 20, so each segment's tests are dropped in order.
    formation = form_sets(records)
    assert [r.test_id for r in formation.before.dropped] == ["10", "9", "last-before"]
    assert [r.test_id for r in formation.inside.dropped] == ["straddle", "last-inside"]
    assert [r.test_id for r in formation.after.dropped] == ["first-after"]
