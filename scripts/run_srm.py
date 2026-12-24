"""Run the k-arm SRM check across all Upworthy tests in DuckDB."""

from pathlib import Path

import duckdb

from experimentguard.srm import srm_check

DB_PATH = Path(__file__).resolve().parents[1] / "transform" / "experimentguard.duckdb"

QUERY = """
SELECT
    t.test_id,
    t.in_flagged_window,
    list(a.impressions ORDER BY a.package_id) AS arm_impressions
FROM fct_tests AS t
JOIN fct_arms AS a
    ON t.test_id = a.test_id
GROUP BY
    t.test_id,
    t.in_flagged_window
ORDER BY t.test_id
"""


def main() -> None:
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        rows = con.execute(QUERY).fetchall()

    # [n_tests, n_flagged] for in_flagged_window = True / False
    summary: dict[bool, list[int]] = {True: [0, 0], False: [0, 0]}

    for _test_id, in_flagged_window, arm_impressions in rows:
        bucket = summary[bool(in_flagged_window)]
        bucket[0] += 1
        bucket[1] += int(srm_check(arm_impressions).flagged)

    groups = [
        (True, "Flagged window (2013-06-25 to 2014-01-10)"),
        (False, "Outside window"),
    ]
    for key, label in groups:
        n_tests, n_flagged = summary[key]
        pct = (100.0 * n_flagged / n_tests) if n_tests else 0.0
        print(f"{label}: {n_tests:,} tests, {n_flagged:,} flagged ({pct:.1f}%)")


if __name__ == "__main__":
    main()
