"""Tests for the Upworthy set-level runner; synthetic databases only."""

import csv
import shutil
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pytest
from scripts import run_set_level
from scripts.run_set_level import (
    check_counts,
    load_records,
    save_set_rows,
    set_rows,
    summarise_all,
)

from experimentguard.segmentsummary import summarise_segment
from experimentguard.setformation import (
    ExperimentRecord,
    SegmentSets,
    SetFormation,
    form_sets,
)
from experimentguard.setlevel import CLAIM_MESSAGE

SEED = 1

# The whole report for the made-up records, down to the run details.
GOLDEN = Path(__file__).parent / "golden" / "set_level_report.md"


def write_marts(path, records):
    """Write records to a DuckDB file shaped like the two dbt marts."""
    with duckdb.connect(str(path)) as con:
        con.execute(
            "CREATE TABLE fct_tests (test_id VARCHAR, n_arms BIGINT, "
            "total_impressions BIGINT, in_flagged_window BOOLEAN, "
            "arm_design VARCHAR, first_created_at TIMESTAMP)"
        )
        con.execute(
            "CREATE TABLE fct_arms (package_id BIGINT, test_id VARCHAR, "
            "impressions BIGINT, clicks BIGINT, click_rate DOUBLE)"
        )
        tests, arms = [], []
        for r in records:
            k = len(r.arm_counts)
            design = "two_arm" if k == 2 else "multi_arm"
            tests.append(
                (
                    r.test_id,
                    k,
                    sum(r.arm_counts),
                    r.in_flagged_window,
                    design,
                    r.first_created_at,
                )
            )
            for impressions in r.arm_counts:
                arms.append((len(arms), r.test_id, impressions, 0, 0.0))
        con.executemany("INSERT INTO fct_tests VALUES (?, ?, ?, ?, ?, ?)", tests)
        # Stored in reverse, so the query must order the arms itself.
        con.executemany("INSERT INTO fct_arms VALUES (?, ?, ?, ?, ?)", arms[::-1])


def load(path):
    with duckdb.connect(str(path), read_only=True) as con:
        return load_records(con)


# --- Query -------------------------------------------------------------------


def test_load_records_returns_every_test_with_its_arms_in_order(tmp_path):
    records = [
        ExperimentRecord("b", datetime(2013, 3, 1, 9, 30), False, (300, 100, 200)),
        # Equal arms must both survive.
        ExperimentRecord("a", datetime(2013, 8, 1), True, (500, 500)),
        # An arm with no impressions is still an arm.
        ExperimentRecord("c", datetime(2014, 3, 1), False, (0, 40, 7, 40)),
        # A missing timestamp must reach form_sets, which counts it.
        ExperimentRecord("d", None, False, (80, 90)),
    ]
    write_marts(tmp_path / "marts.duckdb", records)

    loaded = load(tmp_path / "marts.duckdb")

    assert sorted(loaded, key=lambda r: r.test_id) == sorted(
        records, key=lambda r: r.test_id
    )


# --- Counts and seeds --------------------------------------------------------


def make_segment(n, start, *, prefix, flagged, clumped, rng):
    """Return n tests, one hour apart, with varied sizes and 2 to 5 arms.

    A share of the tests, given by clumped, is assigned in clumps of 2 users.
    """
    records = []
    for i in range(n):
        k = int(rng.integers(2, 6))
        clump = 2 if rng.random() < clumped else 1
        users = int(rng.integers(1_000, 9_000))
        counts = clump * rng.multinomial(users // clump, [1 / k] * k)
        records.append(
            ExperimentRecord(
                f"{prefix}{i:04d}",
                start + timedelta(hours=i),
                flagged,
                tuple(int(c) for c in counts),
            )
        )
    return records


@pytest.fixture(scope="module")
def records():
    """Return records that make every number in the report different.

    Before: 21 sets, 3 dropped, 2 excluded (approximate intervals).
    Inside: 53 sets, 4 dropped, 0 excluded (full intervals).
    After: 3 sets, 19 dropped, 1 excluded (no intervals).
    Two more tests have no timestamp.
    """
    rng = np.random.default_rng(SEED)
    before = make_segment(
        425, datetime(2013, 2, 1), prefix="b", flagged=False, clumped=0.3, rng=rng
    )
    inside = make_segment(
        1_064, datetime(2013, 7, 1), prefix="i", flagged=True, clumped=0.9, rng=rng
    )
    after = make_segment(
        80, datetime(2014, 2, 1), prefix="a", flagged=False, clumped=0.6, rng=rng
    )
    for segment, position in ((before, 10), (before, 200), (after, 5)):
        segment[position] = replace(segment[position], arm_counts=(4, 5))
    missing = [
        ExperimentRecord("no-ts-1", None, False, (500, 510)),
        ExperimentRecord("no-ts-2", None, False, (700, 690, 710)),
    ]
    return [*after, *missing, *inside, *before]


def counts_of(records):
    return (
        len(records),
        sum(len(r.arm_counts) for r in records),
        sum(r.in_flagged_window for r in records),
    )


def test_fixed_values_match_the_plan():
    # Amendment 4, change 4, and the Day 13 devlog entry.
    assert run_set_level.MASTER_SEED == 20261226
    assert run_set_level.EXPECTED_COUNTS == (4_873, 22_666, 1_050)
    # Amendment 5, change 1.
    assert run_set_level.FROZEN_TAG == "setlevel-frozen-2"
    assert run_set_level.RUN_TAG == "setlevel-run-exploratory"


def test_check_counts_stops_on_unexpected_data(records, monkeypatch):
    monkeypatch.setattr(run_set_level, "EXPECTED_COUNTS", counts_of(records))

    check_counts(records)
    with pytest.raises(SystemExit, match="Expected"):
        check_counts(records[:-1])


def test_each_segment_uses_its_planned_streams(records):
    formation = form_sets(records)

    summaries = summarise_all(formation, master_seed=SEED)

    segments = (formation.before, formation.inside, formation.after)
    assert list(summaries) == ["before", "inside", "after"]
    for i, (segment, actual) in enumerate(
        zip(segments, summaries.values(), strict=True)
    ):
        # Children i and i + 3 of spawn(6), rebuilt without calling spawn.
        rng, run_rng = (
            np.random.default_rng(np.random.SeedSequence(SEED, spawn_key=(key,)))
            for key in (i, i + 3)
        )
        assert actual == summarise_segment(segment, rng=rng, run_rng=run_rng)


# --- Per-set results ---------------------------------------------------------


def make_set(counts, start):
    """Return 20 tests, one minute apart, that all have these arm counts."""
    return tuple(
        ExperimentRecord(f"{start}-{i}", start + timedelta(minutes=i), False, counts)
        for i in range(20)
    )


@pytest.fixture
def three_sets():
    """Two sets before, none inside and one after, with hand-computed results."""
    dropped = make_set((900, 100), datetime(2013, 6, 1))[:19]
    return SetFormation(
        before=SegmentSets(
            sets=(
                make_set((520, 480), datetime(2013, 3, 1)),
                make_set((120, 100, 80), datetime(2013, 4, 1, 8, 30, 0, 5_000)),
            ),
            dropped=dropped,
            n_excluded=0,
        ),
        inside=SegmentSets(sets=(), dropped=dropped, n_excluded=0),
        after=SegmentSets(
            sets=(make_set((500, 500), datetime(2014, 3, 1)),),
            dropped=(),
            n_excluded=0,
        ),
        n_missing_timestamp=0,
    )


def test_set_rows_has_one_row_per_complete_set(three_sets):
    rows = set_rows(three_sets)

    assert [(r["segment"], r["position"]) for r in rows] == [
        ("before", 1),
        ("before", 2),
        ("after", 1),
    ]
    assert all(tuple(r) == run_set_level.SET_COLUMNS for r in rows)
    first, second, third = rows
    # 20 x (520, 480): X = 1.6 on 1 df each, so p = 0.206 < 0.5 in every test.
    assert first["first_created_at"] == datetime(2013, 3, 1)
    assert first["last_created_at"] == datetime(2013, 3, 1, 0, 19)
    assert first["sum_x"] == pytest.approx(32)
    assert first["sum_df"] == 20
    assert first["phi"] == pytest.approx(1.6)
    assert first["pooled_p_value"] == pytest.approx(0.0433, abs=5e-5)
    assert first["pooled_flagged"] is False
    assert first["n_p_below_half"] == 20
    assert first["count_flagged"] is True
    # 20 x (120, 100, 80): X = 8 on 2 df each.
    assert second["sum_x"] == pytest.approx(160)
    assert second["sum_df"] == 40
    assert second["phi"] == pytest.approx(4)
    assert second["pooled_flagged"] is True
    # 20 x (500, 500): no imbalance at all.
    assert third["phi"] == 0
    assert third["pooled_p_value"] == 1
    assert third["n_p_below_half"] == 0
    assert third["count_flagged"] is False


def test_saved_rows_keep_full_precision(three_sets, monkeypatch, tmp_path):
    # The folder does not exist yet.
    monkeypatch.setattr(run_set_level, "SETS_PATH", tmp_path / "new" / "sets.csv")
    rows = set_rows(three_sets)

    save_set_rows(rows)

    with run_set_level.SETS_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        saved = list(reader)
    assert tuple(reader.fieldnames) == run_set_level.SET_COLUMNS
    assert saved == [{k: str(v) for k, v in row.items()} for row in rows]
    assert saved[1]["first_created_at"] == "2013-04-01 08:30:00.005000"
    assert float(saved[0]["pooled_p_value"]) == rows[0]["pooled_p_value"]


# --- Frozen run --------------------------------------------------------------


@pytest.fixture(scope="module")
def marts_path(tmp_path_factory, records):
    """Write the synthetic database once, because it takes a few seconds."""
    path = tmp_path_factory.mktemp("marts") / "marts.duckdb"
    write_marts(path, records)
    return path


@pytest.fixture
def small_run(tmp_path, monkeypatch, records, marts_path):
    """Replace the safety steps and the rebuild; tests/test_run_safety.py has those."""
    for name in (
        "check_library_source",
        "check_no_earlier_report",
        "check_clean_tree",
        "check_raw_file",
    ):
        monkeypatch.setattr(run_set_level, name, lambda: None)
    monkeypatch.setattr(run_set_level, "check_tags", lambda: "abc123")
    monkeypatch.setattr(run_set_level, "claim_run", lambda commit: None)
    monkeypatch.setattr(
        run_set_level, "rebuild_marts", lambda path: shutil.copy(marts_path, path)
    )
    monkeypatch.setattr(run_set_level, "REPORT_PATH", tmp_path / "report.md")
    monkeypatch.setattr(
        run_set_level, "SETS_PATH", tmp_path / run_set_level.SETS_PATH.name
    )
    monkeypatch.setattr(run_set_level, "MASTER_SEED", SEED)
    monkeypatch.setattr(run_set_level, "EXPECTED_COUNTS", counts_of(records))
    return tmp_path


def test_report_matches_the_golden_file(small_run):
    run_set_level.frozen_run()

    report = (small_run / "report.md").read_text(encoding="utf-8")
    results, details = report.split("## Run details\n")
    # Read the difference before changing the golden file.
    assert results.rstrip() == GOLDEN.read_text(encoding="utf-8").rstrip()
    assert "\n- Git commit: abc123\n- Git tag: setlevel-frozen-2\n" in details
    assert f"\n- Raw file SHA-256: {run_set_level.SHA256}\n" in details
    assert f"\n- Master seed: {SEED}\n" in details


def test_saved_sets_agree_with_the_report(small_run, records):
    run_set_level.frozen_run()

    with run_set_level.SETS_PATH.open(encoding="utf-8", newline="") as f:
        saved = list(csv.DictReader(f))
    summaries = summarise_all(form_sets(records), master_seed=SEED)
    for name, summary in summaries.items():
        rows = [r for r in saved if r["segment"] == name]
        assert len(rows) == summary.n_sets
        for column, check in (
            ("pooled_flagged", summary.pooled),
            ("count_flagged", summary.count),
        ):
            assert sum(r[column] == "True" for r in rows) == check.n_flagged
        phi = sum(float(r["sum_x"]) for r in rows) / sum(int(r["sum_df"]) for r in rows)
        assert phi == pytest.approx(summary.phi)


def test_sets_are_saved_after_the_tag_and_before_anything_can_fail(
    small_run, monkeypatch
):
    def claim(commit):
        assert not run_set_level.SETS_PATH.exists()
        assert not run_set_level.REPORT_PATH.exists()

    def fail(*args, **kwargs):
        raise RuntimeError("failed after the run tag was pushed")

    monkeypatch.setattr(run_set_level, "claim_run", claim)
    monkeypatch.setattr(run_set_level, "summarise_all", fail)

    with pytest.raises(RuntimeError):
        run_set_level.frozen_run()

    assert run_set_level.SETS_PATH.exists()


def test_printed_output_is_safe_on_any_console(small_run, capsys):
    run_set_level.frozen_run()

    assert capsys.readouterr().out.isascii()


def test_report_shows_empty_segments_as_not_estimable():
    balanced = ExperimentRecord("t", datetime(2013, 3, 1), False, (500, 500))
    summaries = summarise_all(form_sets([balanced]), master_seed=SEED)

    report = run_set_level.format_report(summaries, n_missing_timestamp=2, metadata={})

    assert "Tests with no creation timestamp: 2" in report
    assert "| before | 0 | 1 | 0 |" in report
    assert "| before | not estimable | not estimable |" in report
    no_phi = "| not estimable | not estimable | not estimable | not applicable |"
    assert no_phi in report
    assert "nan" not in report
    # Nothing was flagged, so the report makes no claim.
    assert CLAIM_MESSAGE not in report
