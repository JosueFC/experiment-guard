"""Tests for the Upworthy set-level runner; synthetic databases only."""

from datetime import datetime, timedelta

import duckdb
import numpy as np
import pytest
from scripts import run_set_level
from scripts.run_set_level import check_counts, load_records, summarise_all

from experimentguard.segmentsummary import summarise_segment
from experimentguard.setformation import ExperimentRecord, form_sets
from experimentguard.setlevel import CLAIM_MESSAGE

SEED = 1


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


def make_segment(n, start, *, prefix, flagged, rng):
    """Return n tests, one hour apart, with varied sizes and 2 to 5 arms."""
    return [
        ExperimentRecord(
            f"{prefix}{i:04d}",
            start + timedelta(hours=i),
            flagged,
            tuple(int(c) for c in rng.integers(900, 1_100, size=rng.integers(2, 6))),
        )
        for i in range(n)
    ]


@pytest.fixture(scope="module")
def records():
    """21 sets before, 20 inside, 22 after, plus 3, 0 and 7 left over."""
    rng = np.random.default_rng(SEED)
    return [
        *make_segment(423, datetime(2013, 2, 1), prefix="b", flagged=False, rng=rng),
        *make_segment(400, datetime(2013, 7, 1), prefix="i", flagged=True, rng=rng),
        *make_segment(447, datetime(2014, 2, 1), prefix="a", flagged=False, rng=rng),
    ]


def counts_of(records):
    return (
        len(records),
        sum(len(r.arm_counts) for r in records),
        sum(r.in_flagged_window for r in records),
    )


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


# --- Frozen run --------------------------------------------------------------


@pytest.fixture(scope="module")
def marts_path(tmp_path_factory, records):
    """Write the synthetic database once, because it takes a few seconds."""
    path = tmp_path_factory.mktemp("marts") / "marts.duckdb"
    write_marts(path, records)
    return path


@pytest.fixture
def small_run(tmp_path, monkeypatch, records, marts_path):
    """Point the script at a synthetic database, the test seed and a fake tag."""
    monkeypatch.setattr(run_set_level, "DB_PATH", marts_path)
    monkeypatch.setattr(run_set_level, "REPORT_PATH", tmp_path / "report.md")
    monkeypatch.setattr(run_set_level, "MASTER_SEED", SEED)
    monkeypatch.setattr(run_set_level, "EXPECTED_COUNTS", counts_of(records))
    monkeypatch.setattr(run_set_level, "require_frozen_tag", lambda: "abc123")
    return tmp_path


def test_frozen_run_reports_all_three_segments(small_run, records):
    run_set_level.frozen_run()

    report = (small_run / "report.md").read_text(encoding="utf-8")
    assert "| before | 21 | 3 | 0 |" in report
    assert "| inside | 20 | 0 | 0 |" in report
    assert "| after | 22 | 7 | 0 |" in report
    summary = summarise_all(form_sets(records), master_seed=SEED)["before"]
    low, high = summary.phi_run_ci
    assert f"| before | {summary.phi:.4f} |" in report
    assert f"{low:.4f} to {high:.4f} | yes |" in report
    # These sizes vary far more than random assignment allows, so sets are flagged.
    assert CLAIM_MESSAGE in report
    assert "- Git commit: abc123" in report


def test_frozen_run_refuses_to_run_twice(small_run):
    run_set_level.frozen_run()

    with pytest.raises(SystemExit, match="already exists"):
        run_set_level.frozen_run()


def test_report_shows_empty_segments_as_not_estimable():
    balanced = ExperimentRecord("t", datetime(2013, 3, 1), False, (500, 500))
    summaries = summarise_all(form_sets([balanced]), master_seed=SEED)

    report = run_set_level.format_report(summaries, n_missing_timestamp=2, metadata={})

    assert "Tests with no creation timestamp: 2" in report
    assert "| before | 0 | 1 | 0 |" in report
    assert "| before | not estimable | not estimable |" in report
    assert "nan" not in report
    # Nothing was flagged, so the report makes no claim.
    assert CLAIM_MESSAGE not in report


# --- Guard -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tag", "tagged", "status", "message"),
    [
        ("", "", "", "does not exist yet"),
        ("setlevel-frozen-2", "other", "", "git switch --detach"),
        ("setlevel-frozen-2", "head", " M DEVLOG.md", "clean tree"),
    ],
)
def test_guard_stops_before_the_database_is_opened(
    monkeypatch, tmp_path, tag, tagged, status, message
):
    answers = {
        ("tag", "--list", "setlevel-frozen-2"): tag,
        ("rev-parse", "HEAD"): "head",
        ("rev-parse", "setlevel-frozen-2^{commit}"): tagged,
        ("status", "--porcelain"): status,
    }

    def no_database(*args, **kwargs):
        raise AssertionError("the database was opened")

    monkeypatch.setattr(run_set_level, "REPORT_PATH", tmp_path / "report.md")
    monkeypatch.setattr(run_set_level, "_git", lambda *args: answers[args])
    monkeypatch.setattr(run_set_level.duckdb, "connect", no_database)

    with pytest.raises(SystemExit, match=message):
        run_set_level.frozen_run()


def test_guard_returns_the_tagged_commit(monkeypatch):
    answers = {"tag": "setlevel-frozen-2", "rev-parse": "abc123", "status": ""}
    monkeypatch.setattr(run_set_level, "_git", lambda *args: answers[args[0]])

    assert run_set_level.require_frozen_tag() == "abc123"
