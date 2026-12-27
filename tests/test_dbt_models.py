"""Run a real dbt build on a small made-up CSV and check the marts exactly."""

import csv
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import pytest
from scripts.run_set_level import load_records

from experimentguard.setformation import form_sets

TRANSFORM = Path(__file__).resolve().parents[1] / "transform"
CSV_NAME = "upworthy-archive-exploratory-packages-03.12.2020.csv"

# Same columns and order as the real file, whose first column has no name.
HEADER = [
    "",
    "created_at",
    "updated_at",
    "clickability_test_id",
    "excerpt",
    "headline",
    "lede",
    "slug",
    "eyecatcher_id",
    "impressions",
    "clicks",
    "significance",
    "first_place",
    "winner",
    "share_text",
    "square",
    "test_week",
]

# package_id, test_id, created_at, impressions, clicks
ARMS = [
    # Tests "9" and "10" tie on their earliest arm. The latest arm of "9" comes
    # first, so using the latest arm would reverse their order.
    (0, "9", "2013-03-01 09:00:00.125", 1000, 21),
    (1, "9", "2013-03-01 09:01:00.000", 1050, 23),
    # The earliest arm of "10" is not its first package.
    (2, "10", "2013-03-01 09:02:00.000", 980, 19),
    (3, "10", "2013-03-01 09:00:00.125", 1020, 24),
    (4, "10", "2013-03-01 09:04:00.000", 1040, 26),
    # Arms on both sides of the window start, the later one exactly on it.
    (5, "straddle", "2013-06-24 23:59:59.500", 1200, 30),
    (6, "straddle", "2013-06-25 00:00:00.000", 1100, 25),
    # Every arm on the window's last day.
    (7, "last-inside", "2014-01-10 12:00:00.250", 1500, 45),
    (8, "last-inside", "2014-01-10 23:59:59.999", 1400, 38),
    # Starts exactly when the window has ended.
    (9, "first-after", "2014-01-11 00:00:00.000", 900, 20),
    (10, "first-after", "2014-01-11 00:05:00.000", 950, 22),
]


def write_csv(path):
    """Write ARMS in the real file's layout, in reverse order."""
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        for package_id, test_id, created_at, impressions, clicks in reversed(ARMS):
            values = {
                "": package_id,
                "created_at": created_at,
                "updated_at": "2016-04-02 16:25:54.021",
                "clickability_test_id": test_id,
                "excerpt": "Made-up excerpt",
                "headline": 'A made-up, "quoted" headline',
                "lede": "<p>Made-up lede, with a comma.</p>",
                "slug": f"made-up-{package_id}",
                "eyecatcher_id": "image-1",
                "impressions": impressions,
                "clicks": clicks,
                "significance": 1.8,
                "first_place": package_id % 2 == 0,
                "winner": False,
                "share_text": "",
                "square": "",
                "test_week": 201310,
            }
            writer.writerow([values[name] for name in HEADER])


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
        "last-inside": (1500, 1400),
        "first-after": (900, 950),
    }
    # Too few tests for a set of 20, so each segment's tests are dropped in order.
    formation = form_sets(records)
    assert [r.test_id for r in formation.before.dropped] == ["10", "9"]
    assert [r.test_id for r in formation.inside.dropped] == ["straddle", "last-inside"]
    assert [r.test_id for r in formation.after.dropped] == ["first-after"]
