"""Tests for peeking scenarios inside run_grid."""

from dataclasses import replace
from pathlib import Path

import duckdb
import numpy as np
import pytest
from scripts.run_simulation import GRID_PATH, load_grid, run_grid
from tests.test_run_grid import (
    GIT_COMMIT,
    MASTER_SEED,
    N_REPS,
    TINY_GRID_PATH,
    _write_peeking_grid,
)

from experimentguard.simulate import simulate_peeking_experiment
from experimentguard.srm import srm_check


def test_full_grid_has_189_runnable_scenarios():
    scenarios = load_grid(GRID_PATH)
    runnable_ids = {s.scenario_id for s in scenarios if s.runnable}

    assert len(runnable_ids) == 189
    assert set(range(109, 163)).issubset(runnable_ids)
    assert runnable_ids.isdisjoint(range(244, 271))


@pytest.mark.parametrize(
    ("override"),
    [
        {"treatment_loss": 0.01},
        {"cluster_size": 10},
    ],
)
def test_peeking_with_loss_or_clusters_is_rejected_before_db_exists(
    tmp_path: Path, override: dict
):
    db_path = tmp_path / "results.duckdb"
    scenarios = load_grid(_write_peeking_grid(tmp_path))
    peeking = next(s for s in scenarios if s.n_looks > 1)
    bad = replace(peeking, **override)

    assert bad.runnable is False
    with pytest.raises(ValueError, match="cannot run"):
        run_grid(
            [bad],
            db_path=db_path,
            master_seed=MASTER_SEED,
            n_reps=N_REPS,
            git_commit=GIT_COMMIT,
        )

    assert not db_path.exists()


def test_peeking_rows_replay_simulate_peeking_experiment(tmp_path: Path):
    db_path = tmp_path / "peeking.duckdb"
    scenarios = [s for s in load_grid(_write_peeking_grid(tmp_path)) if s.n_looks > 1]
    assert len(scenarios) == 2

    n_reps = 200
    run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=n_reps,
        git_commit=GIT_COMMIT,
    )

    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            """
            select scenario_id, rep,
                   successes_control, total_control,
                   successes_treatment, total_treatment,
                   stopping_look, nonfinite_looks
            from replications
            order by scenario_id, rep
            """
        ).fetchall()

    expected: list[tuple] = []
    for s in scenarios:
        rng = np.random.default_rng(
            np.random.SeedSequence(MASTER_SEED, spawn_key=(s.scenario_id - 1,))
        )
        for rep in range(1, n_reps + 1):
            res = simulate_peeking_experiment(
                baseline_rate=s.p0,
                relative_lift=s.relative_lift,
                n_per_arm=s.n_per_arm,
                n_looks=s.n_looks,
                seed=rng,
            )
            exp = res.experiment
            expected.append(
                (
                    s.scenario_id,
                    rep,
                    exp.successes_control,
                    exp.total_control,
                    exp.successes_treatment,
                    exp.total_treatment,
                    res.stopping_look,
                    res.nonfinite_looks,
                )
            )

    assert rows == expected
    assert any(row[6] < 5 for row in rows)


def test_one_look_rows_store_stopping_look_1_and_nonfinite_0(tmp_path: Path):
    db_path = tmp_path / "one_look.duckdb"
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
            "select stopping_look, nonfinite_looks from replications"
        ).fetchall()

    assert len(rows) == len(scenarios) * N_REPS
    assert rows == [(1, 0)] * len(rows)


def test_one_look_nonfinite_pvalue_stores_nonfinite_looks_1(tmp_path: Path):
    db_path = tmp_path / "nonfinite.duckdb"
    base = load_grid(TINY_GRID_PATH)[0]
    tiny_rate = replace(base, p0=1e-12, relative_lift=0.0)

    run_grid(
        [tiny_rate],
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            "select stopping_look, nonfinite_looks from replications"
        ).fetchall()

    assert len(rows) == N_REPS
    assert rows == [(1, 1)] * N_REPS


def test_peeking_with_no_testable_look_stores_five_nonfinite_looks(tmp_path: Path):
    db_path = tmp_path / "peeking_nonfinite.duckdb"
    scenarios = load_grid(_write_peeking_grid(tmp_path))
    peeking = next(s for s in scenarios if s.n_looks > 1)
    assert peeking.n_looks == 5

    run_grid(
        [replace(peeking, p0=1e-12, relative_lift=0.0)],
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=GIT_COMMIT,
    )

    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            "select stopping_look, nonfinite_looks from replications"
        ).fetchall()

    assert rows == [(5, 5)] * N_REPS


def test_peeking_rows_have_peeking_flagged_and_matching_srm_pvalue(tmp_path: Path):
    db_path = tmp_path / "peeking_srm.duckdb"
    scenarios = [s for s in load_grid(_write_peeking_grid(tmp_path)) if s.n_looks > 1]

    # Enough replications to include stops at the first look.
    n_reps = 200
    run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=n_reps,
        git_commit=GIT_COMMIT,
    )

    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(
            """
            select total_control, total_treatment, srm_p_value, peeking_flagged
            from replications
            """
        ).fetchall()

    assert len(rows) == len(scenarios) * n_reps
    for n_ctrl, n_trt, srm_p_value, peeking_flagged in rows:
        assert peeking_flagged is True
        assert srm_p_value == srm_check((n_ctrl, n_trt)).p_value
