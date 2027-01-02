"""Tests for run_grid resume, idempotency, stream fidelity, and crash safety."""

from dataclasses import replace
from pathlib import Path

import duckdb
import numpy as np
import pytest
import scripts.run_simulation as run_sim
import yaml
from scripts.run_simulation import load_grid, run_grid

from experimentguard.proportions import two_proportion_ztest
from experimentguard.simulate import simulate_binary_experiment
from experimentguard.srm import srm_check

TINY_GRID_PATH = Path(__file__).resolve().parents[1] / "config" / "grid_tiny.yaml"
MASTER_SEED = 1
N_REPS = 5
GIT_COMMIT = "abc1234"


def _read_replications(db_path: Path) -> list[tuple]:
    with duckdb.connect(str(db_path), read_only=True) as con:
        return con.execute(
            """
            select scenario_id, rep, successes_control, total_control,
                   successes_treatment, total_treatment
            from replications
            order by scenario_id, rep
            """
        ).fetchall()


def _read_done_scenarios(db_path: Path) -> list[int]:
    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            "select scenario_id from scenarios order by scenario_id"
        ).fetchall()
    return [row[0] for row in rows]


def _write_peeking_grid(tmp_path: Path) -> Path:
    data = yaml.safe_load(TINY_GRID_PATH.read_text(encoding="utf-8"))
    data["blocks"].append(
        {
            "name": "peeking",
            "failure_factor": "n_looks",
            "defaults": {"cluster_size": 1, "treatment_loss": 0.0, "rho": 0.0},
            "levels": [5],
        }
    )
    bad_path = tmp_path / "grid_with_peeking.yaml"
    bad_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return bad_path


def test_run_grid_runs_all_scenarios_and_stores_expected_rows(tmp_path: Path):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    ran = run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    assert ran == [s.scenario_id for s in scenarios]
    assert len(_read_replications(db_path)) == len(scenarios) * N_REPS
    assert _read_done_scenarios(db_path) == [s.scenario_id for s in scenarios]


def test_run_grid_rerun_is_idempotent_and_skips_finished(tmp_path: Path):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    first_ran = run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )
    first_rows = _read_replications(db_path)

    second_ran = run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )
    second_rows = _read_replications(db_path)

    assert first_ran == [s.scenario_id for s in scenarios]
    assert second_ran == []
    assert second_rows == first_rows


def test_run_grid_resumes_after_partial_run_with_identical_results(tmp_path: Path):
    full_db = tmp_path / "full.duckdb"
    partial_db = tmp_path / "partial.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios,
        db_path=full_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    midpoint = len(scenarios) // 2
    first_ran = run_grid(
        scenarios[:midpoint],
        db_path=partial_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )
    assert first_ran == [s.scenario_id for s in scenarios[:midpoint]]
    assert len(_read_replications(partial_db)) == midpoint * N_REPS

    resumed_ran = run_grid(
        scenarios,
        db_path=partial_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )
    assert resumed_ran == [s.scenario_id for s in scenarios[midpoint:]]
    assert _read_replications(partial_db) == _read_replications(full_db)


def test_run_grid_subset_matches_same_scenarios_from_full_run(tmp_path: Path):
    full_db = tmp_path / "full.duckdb"
    subset_db = tmp_path / "subset.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)
    subset = [scenarios[0], scenarios[-1]]
    subset_ids = {s.scenario_id for s in subset}

    run_grid(
        scenarios,
        db_path=full_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )
    ran = run_grid(
        subset,
        db_path=subset_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    assert ran == [s.scenario_id for s in subset]
    full_matching = [r for r in _read_replications(full_db) if r[0] in subset_ids]
    assert _read_replications(subset_db) == full_matching


def test_run_grid_uses_exact_seed_stream_and_passes_all_settings(tmp_path: Path):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    expected_rows: list[tuple] = []
    for s in scenarios:
        rng = np.random.default_rng(
            np.random.SeedSequence(MASTER_SEED, spawn_key=(s.scenario_id - 1,))
        )
        for rep in range(1, N_REPS + 1):
            exp = simulate_binary_experiment(
                baseline_rate=s.p0,
                relative_lift=s.relative_lift,
                n_per_arm=s.n_per_arm,
                cluster_size=s.cluster_size,
                treatment_loss=s.treatment_loss,
                seed=rng,
            )
            expected_rows.append(
                (
                    s.scenario_id,
                    rep,
                    exp.successes_control,
                    exp.total_control,
                    exp.successes_treatment,
                    exp.total_treatment,
                )
            )

    assert _read_replications(db_path) == expected_rows


@pytest.mark.parametrize(
    ("bad_seed", "bad_n_reps", "bad_commit"),
    [
        (MASTER_SEED + 1, N_REPS, GIT_COMMIT),
        (MASTER_SEED, N_REPS + 1, GIT_COMMIT),
        (MASTER_SEED, N_REPS, "def5678"),
    ],
)
def test_run_grid_rejects_run_metadata_mismatch(
    tmp_path: Path, bad_seed: int, bad_n_reps: int, bad_commit: str
):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios[:1],
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    with pytest.raises(ValueError):
        run_grid(
            scenarios,
            db_path=db_path,
            master_seed=bad_seed,
            n_reps=bad_n_reps,
            git_commit=bad_commit,
        )


def test_run_grid_rejects_changed_scenario_settings(tmp_path: Path):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios[:1],
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    changed = replace(scenarios[0], treatment_loss=0.5)
    with pytest.raises(ValueError):
        run_grid(
            [changed],
            db_path=db_path,
            master_seed=MASTER_SEED,
            n_reps=N_REPS,
            git_commit=GIT_COMMIT,
        )


def test_run_grid_checks_all_finished_scenarios_before_writing(tmp_path: Path):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios[-1:],
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    changed = replace(scenarios[-1], treatment_loss=0.5)
    with pytest.raises(ValueError, match="settings mismatch"):
        run_grid(
            [scenarios[0], changed],
            db_path=db_path,
            master_seed=MASTER_SEED,
            n_reps=N_REPS,
            git_commit=GIT_COMMIT,
        )

    assert _read_done_scenarios(db_path) == [scenarios[-1].scenario_id]


@pytest.mark.parametrize("helper_name", ["_insert_replications", "_insert_scenario"])
def test_run_grid_rolls_back_on_write_crash_and_resumes_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, helper_name: str
):
    clean_db = tmp_path / "clean.duckdb"
    crash_db = tmp_path / "crash.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios,
        db_path=clean_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    real = getattr(run_sim, helper_name)
    calls: list[int] = []

    def fail_on_second(*args, **kwargs):
        real(*args, **kwargs)  # the write happens
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("crash")

    monkeypatch.setattr(run_sim, helper_name, fail_on_second)
    with pytest.raises(RuntimeError, match="crash"):
        run_grid(
            scenarios,
            db_path=crash_db,
            master_seed=MASTER_SEED,
            n_reps=N_REPS,
            git_commit=GIT_COMMIT,
        )

    assert _read_done_scenarios(crash_db) == [scenarios[0].scenario_id]
    assert {r[0] for r in _read_replications(crash_db)} == {scenarios[0].scenario_id}

    monkeypatch.setattr(run_sim, helper_name, real)
    resumed_ran = run_grid(
        scenarios,
        db_path=crash_db,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    assert resumed_ran == [s.scenario_id for s in scenarios[1:]]
    assert _read_done_scenarios(crash_db) == [s.scenario_id for s in scenarios]
    assert _read_replications(crash_db) == _read_replications(clean_db)


def test_run_grid_is_reproducible_across_separate_databases(tmp_path: Path):
    db_a = tmp_path / "a.duckdb"
    db_b = tmp_path / "b.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios,
        db_path=db_a,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )
    run_grid(
        scenarios,
        db_path=db_b,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    assert _read_replications(db_a) == _read_replications(db_b)


def test_run_grid_stores_exact_analysis_columns(tmp_path: Path):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)

    run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            """
            select s.block, s.n_looks,
                   r.successes_control, r.total_control,
                   r.successes_treatment, r.total_treatment,
                   r.estimate, r.standard_error, r.ci_lower, r.ci_upper, r.p_value,
                   r.srm_p_value, r.srm_flagged, r.peeking_flagged, r.pooled_p_value
            from replications r
            join scenarios s on s.scenario_id = r.scenario_id
            order by r.scenario_id, r.rep
            """
        ).fetchall()

    assert len(rows) == len(scenarios) * N_REPS

    for (
        block,
        n_looks,
        s_ctrl,
        n_ctrl,
        s_trt,
        n_trt,
        estimate,
        se,
        ci_lower,
        ci_upper,
        p_value,
        srm_p_value,
        srm_flagged,
        peeking_flagged,
        pooled_p_value,
    ) in rows:
        z_res = two_proportion_ztest(
            successes_control=s_ctrl,
            total_control=n_ctrl,
            successes_treatment=s_trt,
            total_treatment=n_trt,
        )
        assert estimate == z_res.difference
        assert se == z_res.se
        assert ci_lower == z_res.ci_lower
        assert ci_upper == z_res.ci_upper
        assert p_value == z_res.p_value

        srm_res = srm_check((n_ctrl, n_trt))
        assert srm_p_value == srm_res.p_value
        assert srm_flagged is bool(srm_res.flagged)

        if n_looks == 1:
            assert peeking_flagged is False

        if block == "core":
            pooled_res = two_proportion_ztest(
                successes_control=s_ctrl,
                total_control=n_ctrl,
                successes_treatment=s_trt,
                total_treatment=n_trt,
                pooled=True,
            )
            assert pooled_p_value == pooled_res.p_value
        else:
            assert pooled_p_value is None


def test_run_grid_prints_one_progress_line_per_stored_scenario(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)[:2]
    settings = {
        "db_path": db_path,
        "master_seed": MASTER_SEED,
        "n_reps": N_REPS,
        "git_commit": GIT_COMMIT,
    }

    run_grid(scenarios, **settings)
    assert capsys.readouterr().out.splitlines() == [
        "Scenario 1 stored.",
        "Scenario 2 stored.",
    ]

    run_grid(scenarios, **settings)
    assert capsys.readouterr().out == ""


def test_master_seed_matches_ademp_plan():
    assert run_sim.MASTER_SEED == 20261215


@pytest.mark.parametrize(
    "column",
    ["python_version", "numpy_version", "scipy_version"],
)
def test_resume_rejects_version_mismatch(tmp_path: Path, column: str):
    db_path = tmp_path / "version_mismatch.duckdb"
    scenarios = load_grid(TINY_GRID_PATH)[:1]

    run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    with duckdb.connect(str(db_path)) as con:
        con.execute(f"update run_info set {column} = '0.0.0'")

    with pytest.raises(ValueError, match="run_info mismatch"):
        run_grid(
            scenarios,
            db_path=db_path,
            master_seed=MASTER_SEED,
            n_reps=N_REPS,
            git_commit=GIT_COMMIT,
        )
