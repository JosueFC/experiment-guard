"""Export Upworthy arms and total impressions per test, for the count-only block."""

import csv
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "transform" / "experimentguard.duckdb"
OUT_PATH = ROOT / "data" / "derived" / "upworthy_test_sizes.csv"

COLUMNS = ("n_arms", "total_impressions")

# Matches the min_expected default of eligible_tests in experimentguard.setlevel.
MIN_EXPECTED = 5

# Omit test_id, dates, in_flagged_window and per-arm counts so no SRM statistic
# can be computed from this file. Sort by both columns because simulations draw
# rows by position, so row order is part of what a seed means.
QUERY = """
SELECT n_arms, total_impressions
FROM fct_tests
ORDER BY n_arms, total_impressions
"""


def is_excluded(n_arms: int, total_impressions: int) -> bool:
    """Return True if Amendment 2's eligibility rule excludes this test."""
    return n_arms < 2 or total_impressions / n_arms < MIN_EXPECTED


def write_sizes(rows: Sequence[tuple[int, int]], path: Path) -> None:
    """Write rows with a header and LF line endings on every platform."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def main() -> None:
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        rows = con.execute(QUERY).fetchall()
    if not rows:
        raise SystemExit("fct_tests is empty; run dbt build from transform/ first")

    write_sizes(rows, OUT_PATH)

    n_rows = len(rows)
    arms = Counter(n_arms for n_arms, _ in rows)
    smallest = min(total / n_arms for n_arms, total in rows)
    # Always-2 setting: every test's total is split over 2 arms, whatever its
    # real arm count. Drawn setting: each test keeps its own arm count.
    excluded_always_two = sum(is_excluded(2, total) for _, total in rows)
    excluded_drawn = sum(is_excluded(n_arms, total) for n_arms, total in rows)

    print(f"Wrote {OUT_PATH.relative_to(ROOT).as_posix()}")
    print(f"Rows: {n_rows:,}")
    print(f"Single-arm tests: {arms[1]:,}")
    print(f"Smallest total_impressions / n_arms: {smallest:.2f}")
    print("Excluded from the pool:")
    print(f"  always-2 setting: {excluded_always_two:,}")
    print(f"  drawn setting: {excluded_drawn:,}")
    print("Tests by number of arms:")
    for n_arms, n_tests in sorted(arms.items()):
        print(f"  {n_arms:>2}: {n_tests:>5,} ({n_tests / n_rows:.1%})")


if __name__ == "__main__":
    main()
