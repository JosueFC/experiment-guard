import csv
import math
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest
import scripts.run_simulation as run_sim
import scripts.summarize_simulation as summarize_sim
from scripts.run_simulation import Scenario, load_grid
from scripts.summarize_simulation import check_main_run, summarize_database
from tests.test_run_grid import GIT_COMMIT, TINY_GRID_PATH


def _scenario(scenario_id: int = 1, **changes) -> Scenario:
    base = load_grid(TINY_GRID_PATH)[0]
    return replace(base, scenario_id=scenario_id, **changes)


def _row(**changes) -> dict:
    row = {
        "estimate": 0.01,
        "standard_error": 0.01,
        "ci_lower": -0.01,
        "ci_upper": 0.03,
        "p_value": 0.5,
        "srm_flagged": False,
        "peeking_flagged": False,
        "pooled_p_value": None,
        "nonfinite_looks": 0,
    }
    return row | changes


def _make_db(
    db_path: Path, data: dict[Scenario, list[dict]], *, n_reps: int = 4
) -> Path:
    """Write made-up rows with the runner's own schema. Nothing is simulated."""
    with duckdb.connect(str(db_path)) as con:
        run_sim._init_db(con)
        run_sim._check_or_store_run_info(
            con, master_seed=1, n_reps=n_reps, git_commit=GIT_COMMIT
        )
        for scenario, rows in data.items():
            run_sim._insert_scenario(con, scenario)
            run_sim._insert_replications(
                con,
                [
                    (
                        scenario.scenario_id,
                        rep,
                        200,
                        1000,
                        210,
                        1000,
                        r["estimate"],
                        r["standard_error"],
                        r["ci_lower"],
                        r["ci_upper"],
                        r["p_value"],
                        0.5,
                        r["srm_flagged"],
                        r["peeking_flagged"],
                        r["pooled_p_value"],
                        1,
                        r["nonfinite_looks"],
                    )
                    for rep, r in enumerate(rows, start=1)
                ],
            )
    return db_path


def _by_measure(rows: list[dict], scenario_id: int = 1) -> dict[str, dict]:
    return {row["measure"]: row for row in rows if row["scenario_id"] == scenario_id}


def test_core_null_scenario(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    db_path = _make_db(
        tmp_path / "core_null.duckdb",
        {
            s: [
                _row(p_value=0.5, pooled_p_value=0.01),
                _row(p_value=0.01, pooled_p_value=0.01, srm_flagged=True),
                _row(p_value=0.5, pooled_p_value=0.05),
                _row(p_value=math.nan, pooled_p_value=math.nan),
            ]
        },
    )

    out = summarize_database(db_path)
    measures = _by_measure(out, scenario_id=1)

    assert "type_i_error" in measures
    assert "power" not in measures
    assert measures["type_i_error"]["value"] == pytest.approx(0.25)
    assert measures["type_i_error"]["mcse"] == pytest.approx(math.sqrt(3 / 64))
    assert measures["type_i_error"]["n_nonfinite"] == 1
    assert measures["type_i_error"]["role"] is None
    assert measures["coverage"]["value"] == pytest.approx(1.0)

    assert measures["srm_rate"]["value"] == pytest.approx(0.25)
    assert measures["srm_rate"]["role"] == "false_alarm"

    assert measures["peeking_rate"]["value"] == pytest.approx(0.0)
    assert measures["peeking_rate"]["role"] == "false_alarm"

    assert "pooled_type_i_error" in measures
    assert measures["pooled_type_i_error"]["value"] == pytest.approx(0.5)
    assert measures["pooled_type_i_error"]["n_nonfinite"] == 1
    assert measures["pooled_type_i_error"]["role"] is None


def test_core_with_effect_has_power_and_no_pooled_row(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.02)
    db_path = _make_db(
        tmp_path / "core_effect.duckdb",
        {
            s: [
                _row(p_value=0.01),
                _row(p_value=0.5),
                _row(p_value=0.5),
                _row(p_value=0.5),
            ]
        },
    )

    measures = _by_measure(summarize_database(db_path), scenario_id=1)

    assert "power" in measures
    assert "type_i_error" not in measures
    assert "pooled_type_i_error" not in measures
    assert measures["power"]["value"] == pytest.approx(0.25)


@pytest.mark.parametrize(
    ("scenario_kwargs", "flag_key", "rate_measure"),
    [
        (
            {"block": "srm", "theta": 0.0, "treatment_loss": 0.01},
            "srm_flagged",
            "srm_rate",
        ),
        (
            {"block": "peeking", "theta": 0.0, "n_looks": 5},
            "peeking_flagged",
            "peeking_rate",
        ),
    ],
)
def test_failure_blocks_report_detection_and_no_pooled_row(
    tmp_path: Path, scenario_kwargs: dict, flag_key: str, rate_measure: str
):
    s = _scenario(scenario_id=1, **scenario_kwargs)
    db_path = _make_db(
        tmp_path / "failure.duckdb",
        {
            s: [
                _row(**{flag_key: True}),
                _row(**{flag_key: True}),
                _row(**{flag_key: False}),
                _row(**{flag_key: False}),
            ]
        },
    )

    measures = _by_measure(summarize_database(db_path), scenario_id=1)

    assert "pooled_type_i_error" not in measures
    assert measures[rate_measure]["role"] == "detection"
    assert measures[rate_measure]["value"] == pytest.approx(0.5)


def test_two_scenarios_do_not_mix(tmp_path: Path):
    s1 = _scenario(scenario_id=1, block="core", theta=0.0)
    s2 = _scenario(scenario_id=2, block="core", theta=0.0)
    db_path = _make_db(
        tmp_path / "two.duckdb",
        {
            s1: [
                _row(p_value=0.01, pooled_p_value=0.5),
                _row(p_value=0.5, pooled_p_value=0.5),
                _row(p_value=0.5, pooled_p_value=0.5),
                _row(p_value=0.5, pooled_p_value=0.5),
            ],
            s2: [
                _row(p_value=0.01, pooled_p_value=0.5),
                _row(p_value=0.01, pooled_p_value=0.5),
                _row(p_value=0.01, pooled_p_value=0.5),
                _row(p_value=0.5, pooled_p_value=0.5),
            ],
        },
    )

    out = summarize_database(db_path)
    m1 = _by_measure(out, scenario_id=1)
    m2 = _by_measure(out, scenario_id=2)

    assert m1["type_i_error"]["value"] == pytest.approx(0.25)
    assert m2["type_i_error"]["value"] == pytest.approx(0.75)


def test_incomplete_scenario_raises_value_error(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    db_path = _make_db(
        tmp_path / "incomplete.duckdb",
        {s: [_row(), _row(), _row()]},
        n_reps=4,
    )

    with pytest.raises(ValueError, match="expected 4 rows"):
        summarize_database(db_path)


def test_check_main_run(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    db_path = _make_db(
        tmp_path / "main_check.duckdb",
        {s: [_row(), _row(), _row(), _row()]},
        n_reps=4,
    )

    # Exact match passes.
    check_main_run(db_path, master_seed=1, n_reps=4, n_scenarios=1)

    # Changing one requirement at a time raises ValueError.
    with pytest.raises(ValueError, match="master_seed"):
        check_main_run(db_path, master_seed=2, n_reps=4, n_scenarios=1)

    with pytest.raises(ValueError, match="n_reps"):
        check_main_run(db_path, master_seed=1, n_reps=5, n_scenarios=1)

    with pytest.raises(ValueError, match="n_scenarios"):
        check_main_run(db_path, master_seed=1, n_reps=4, n_scenarios=2)


def test_main_refuses_a_database_that_is_not_the_main_study(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    db_path = _make_db(tmp_path / "trial.duckdb", {s: [_row(), _row(), _row(), _row()]})
    output_path = tmp_path / "performance.csv"
    monkeypatch.setattr(summarize_sim, "DB_PATH", db_path)
    monkeypatch.setattr(summarize_sim, "OUTPUT_PATH", output_path)

    with pytest.raises(ValueError, match="master_seed"):
        summarize_sim.main()

    assert not output_path.exists()


def test_core_null_pass_rule_and_other_rows(tmp_path: Path):
    # Passing: type_i_error = 1/4 = 0.25 (passes), coverage = 3/4 = 0.75 (passes)
    s_pass = _scenario(scenario_id=1, block="core", theta=0.0)
    # Failing: type_i_error = 2/4 = 0.50 (fails), coverage = 2/4 = 0.50 (fails)
    s_fail = _scenario(scenario_id=2, block="core", theta=0.0)

    db_path = _make_db(
        tmp_path / "core_null_pass.duckdb",
        {
            s_pass: [
                _row(p_value=0.01, ci_lower=-0.01, ci_upper=0.03, pooled_p_value=0.5),
                _row(p_value=0.5, ci_lower=-0.01, ci_upper=0.03, pooled_p_value=0.5),
                _row(p_value=0.5, ci_lower=-0.01, ci_upper=0.03, pooled_p_value=0.5),
                _row(p_value=0.5, ci_lower=0.02, ci_upper=0.04, pooled_p_value=0.5),
            ],
            s_fail: [
                _row(p_value=0.01, ci_lower=-0.01, ci_upper=0.03, pooled_p_value=0.5),
                _row(p_value=0.01, ci_lower=-0.01, ci_upper=0.03, pooled_p_value=0.5),
                _row(p_value=0.5, ci_lower=0.02, ci_upper=0.04, pooled_p_value=0.5),
                _row(p_value=0.5, ci_lower=0.02, ci_upper=0.04, pooled_p_value=0.5),
            ],
        },
    )

    out = summarize_database(db_path)
    m_pass = _by_measure(out, scenario_id=1)
    m_fail = _by_measure(out, scenario_id=2)

    assert m_pass["type_i_error"]["passed"] is True
    assert m_pass["coverage"]["passed"] is True
    assert m_fail["type_i_error"]["passed"] is False
    assert m_fail["coverage"]["passed"] is False

    for name in (
        "bias",
        "empirical_se",
        "srm_rate",
        "peeking_rate",
        "pooled_type_i_error",
    ):
        assert m_pass[name]["passed"] is None
        assert m_fail[name]["passed"] is None


def test_core_with_effect_coverage_has_verdict_and_power_is_none(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.02)
    db_path = _make_db(
        tmp_path / "core_effect_pass.duckdb",
        {
            s: [
                _row(p_value=0.01, ci_lower=0.00, ci_upper=0.04),
                _row(p_value=0.5, ci_lower=0.00, ci_upper=0.04),
                _row(p_value=0.5, ci_lower=0.00, ci_upper=0.04),
                _row(p_value=0.5, ci_lower=0.05, ci_upper=0.07),
            ]
        },
    )

    measures = _by_measure(summarize_database(db_path), scenario_id=1)
    assert measures["coverage"]["passed"] is True
    assert measures["power"]["passed"] is None


def test_non_core_null_has_none_for_every_passed(tmp_path: Path):
    s = _scenario(scenario_id=1, block="srm", theta=0.0, treatment_loss=0.01)
    db_path = _make_db(
        tmp_path / "non_core_null.duckdb",
        {s: [_row(), _row(), _row(), _row()]},
    )

    rows = summarize_database(db_path)
    assert rows
    assert all(row["passed"] is None for row in rows)


def test_nonfinite_looks_counts_repeat_on_every_row(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    db_path = _make_db(
        tmp_path / "looks.duckdb",
        {
            s: [
                _row(nonfinite_looks=0),
                _row(nonfinite_looks=2),
                _row(nonfinite_looks=0),
                _row(nonfinite_looks=1),
            ]
        },
    )

    rows = summarize_database(db_path)
    assert rows
    assert all(row["n_nonfinite_look_reps"] == 2 for row in rows)
    assert all(row["n_nonfinite_looks"] == 3 for row in rows)


def test_main_writes_csv_with_all_columns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    s = _scenario(
        scenario_id=1,
        block="core",
        n_per_arm=1_000,
        p0=0.20,
        effect_key="null",
        theta=0.0,
        relative_lift=0.0,
        cluster_size=1,
        treatment_loss=0.0,
        n_looks=1,
        rho=0.0,
    )
    db_path = _make_db(
        tmp_path / "main.duckdb",
        {s: [_row(pooled_p_value=0.5) for _ in range(4)]},
    )
    out_path = tmp_path / "performance.csv"

    monkeypatch.setattr(summarize_sim, "check_main_run", lambda _path: None)
    monkeypatch.setattr(summarize_sim, "DB_PATH", db_path)
    monkeypatch.setattr(summarize_sim, "OUTPUT_PATH", out_path)

    summarize_sim.main()

    assert out_path.exists()
    with out_path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert reader.fieldnames == [
        "scenario_id",
        "block",
        "n_per_arm",
        "p0",
        "effect_key",
        "theta",
        "relative_lift",
        "cluster_size",
        "treatment_loss",
        "n_looks",
        "rho",
        "measure",
        "role",
        "value",
        "mcse",
        "n_sim",
        "n_nonfinite",
        "passed",
        "n_nonfinite_look_reps",
        "n_nonfinite_looks",
    ]
    assert len(rows) > 0
    assert rows[0]["block"] == "core"
    assert rows[0]["n_per_arm"] == "1000"
    assert rows[0]["n_looks"] == "1"
    assert rows[0]["effect_key"] == "null"


def test_each_verdict_uses_its_own_z(tmp_path: Path):
    # 33 of 400 replications reject and the same 33 intervals miss 0. Both rates
    # are 0.0325 from nominal: inside 3.11 standard errors, outside 2.77.
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    rows = [_row(p_value=0.01, ci_lower=0.01) for _ in range(33)]
    rows += [_row() for _ in range(367)]
    db_path = _make_db(tmp_path / "z.duckdb", {s: rows}, n_reps=400)

    measures = _by_measure(summarize_database(db_path))

    assert measures["coverage"]["passed"] is True
    assert measures["type_i_error"]["passed"] is False


def test_every_row_carries_its_own_scenario_columns(tmp_path: Path):
    s1 = _scenario(
        scenario_id=1,
        block="core",
        n_per_arm=1_000,
        p0=0.05,
        effect_key="null",
        theta=0.0,
        relative_lift=0.0,
        cluster_size=1,
        treatment_loss=0.0,
        n_looks=1,
        rho=0.0,
    )
    s2 = _scenario(
        scenario_id=2,
        block="peeking",
        n_per_arm=10_000,
        p0=0.20,
        effect_key="d50",
        theta=0.03,
        relative_lift=0.15,
        cluster_size=10,
        treatment_loss=0.02,
        n_looks=20,
        rho=0.05,
    )

    db_path = _make_db(
        tmp_path / "scenario_cols.duckdb",
        {
            s1: [_row(pooled_p_value=0.5) for _ in range(4)],
            s2: [_row() for _ in range(4)],
        },
    )

    rows = summarize_database(db_path)
    s1_rows = [r for r in rows if r["scenario_id"] == 1]
    s2_rows = [r for r in rows if r["scenario_id"] == 2]
    assert s1_rows
    assert s2_rows

    for r in s1_rows:
        assert r["block"] == "core"
        assert r["n_per_arm"] == 1_000
        assert r["p0"] == 0.05
        assert r["effect_key"] == "null"
        assert r["theta"] == 0.0
        assert r["relative_lift"] == 0.0
        assert r["cluster_size"] == 1
        assert r["treatment_loss"] == 0.0
        assert r["n_looks"] == 1
        assert r["rho"] == 0.0

    for r in s2_rows:
        assert r["block"] == "peeking"
        assert r["n_per_arm"] == 10_000
        assert r["p0"] == 0.20
        assert r["effect_key"] == "d50"
        assert r["theta"] == 0.03
        assert r["relative_lift"] == 0.15
        assert r["cluster_size"] == 10
        assert r["treatment_loss"] == 0.02
        assert r["n_looks"] == 20
        assert r["rho"] == 0.05


def test_coverage_row_reports_n_no_interval_as_n_nonfinite(tmp_path: Path):
    s = _scenario(scenario_id=1, block="core", theta=0.0)
    db_path = _make_db(
        tmp_path / "missing_intervals.duckdb",
        {
            s: [
                _row(
                    standard_error=0.0,
                    ci_lower=0.0,
                    ci_upper=0.0,
                    p_value=math.nan,
                    pooled_p_value=0.5,
                ),
                _row(ci_lower=math.nan, pooled_p_value=0.5),
                _row(p_value=math.nan, pooled_p_value=0.5),  # bad p-value only
                _row(pooled_p_value=0.5),
            ]
        },
    )

    measures = _by_measure(summarize_database(db_path), scenario_id=1)
    assert measures["coverage"]["n_nonfinite"] == 2
    assert measures["type_i_error"]["n_nonfinite"] == 3
