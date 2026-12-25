"""Tests for the Upworthy test-size export; no real data is used."""

import duckdb
import pytest
from scripts import export_test_sizes
from scripts.export_test_sizes import is_excluded, write_sizes

from experimentguard.setlevel import eligible_tests


@pytest.mark.parametrize(
    "counts",
    [
        [500],  # one arm: excluded however large
        [4, 5],  # expected 4.5: excluded
        [5, 5],  # expected 5.0: kept
        [4, 5, 5, 5],  # expected 4.75: excluded
        [0, 5, 5, 10],  # expected 5.0: kept, despite an empty arm
    ],
)
def test_is_excluded_agrees_with_eligible_tests(counts):
    _, n_excluded = eligible_tests([counts])

    assert is_excluded(len(counts), sum(counts)) == bool(n_excluded)


def test_write_sizes_creates_folder_and_writes_exact_bytes(tmp_path):
    path = tmp_path / "derived" / "sizes.csv"

    write_sizes([(2, 100), (3, 90)], path)

    assert path.read_bytes() == b"n_arms,total_impressions\n2,100\n3,90\n"


def test_main_exports_sorted_counts_only(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "test.duckdb"
    out_path = tmp_path / "derived" / "sizes.csv"
    with duckdb.connect(str(db_path)) as con:
        con.execute(
            "CREATE TABLE fct_tests AS SELECT * FROM (VALUES "
            "('a', 4, 15, true), ('b', 2, 900, false), ('c', 2, 100, false)"
            ") AS t(test_id, n_arms, total_impressions, in_flagged_window)"
        )
    monkeypatch.setattr(export_test_sizes, "ROOT", tmp_path)
    monkeypatch.setattr(export_test_sizes, "DB_PATH", db_path)
    monkeypatch.setattr(export_test_sizes, "OUT_PATH", out_path)

    export_test_sizes.main()

    assert out_path.read_text(encoding="utf-8").splitlines() == [
        "n_arms,total_impressions",
        "2,100",
        "2,900",
        "4,15",
    ]
    # 15 impressions: 7.5 per arm over 2 arms (kept), 3.75 over 4 (excluded).
    printed = capsys.readouterr().out
    assert "always-2 setting: 0" in printed
    assert "drawn setting: 1" in printed
