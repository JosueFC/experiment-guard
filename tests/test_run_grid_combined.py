"""Tests for combined scenarios (peeking, clusters, correlation, loss) in run_grid."""

from pathlib import Path

import duckdb
import numpy as np
from scripts.run_simulation import GRID_PATH, load_grid, run_grid
from tests.test_run_grid import GIT_COMMIT, MASTER_SEED

from experimentguard.simulate import simulate_peeking_experiment


def test_combined_rows_replay_simulate_peeking_experiment_and_stop_early(
    tmp_path: Path,
):
    db_path = tmp_path / "combined.duckdb"
    scenarios = load_grid(GRID_PATH)[243:246]  # scenarios 244-246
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
                cluster_size=s.cluster_size,
                treatment_loss=s.treatment_loss,
                rho=s.rho,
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


def test_whole_grid_runs_all_270_scenarios_with_one_rep(tmp_path: Path):
    db_path = tmp_path / "full_grid_1rep.duckdb"
    scenarios = load_grid(GRID_PATH)

    ran_ids = run_grid(
        scenarios,
        db_path=db_path,
        master_seed=MASTER_SEED,
        n_reps=1,
        git_commit=GIT_COMMIT,
    )

    assert ran_ids == list(range(1, 271))
