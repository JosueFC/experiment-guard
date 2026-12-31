"""Tests for correlated (rho > 0) scenarios inside run_grid."""

from pathlib import Path

import duckdb
import numpy as np
from scripts.run_simulation import GRID_PATH, load_grid, run_grid
from tests.test_run_grid import GIT_COMMIT, MASTER_SEED, N_REPS

from experimentguard.simulate import simulate_binary_experiment


def test_correlation_rows_replay_simulate_binary_experiment_with_rho(tmp_path: Path):
    db_path = tmp_path / "correlation.duckdb"
    # Scenarios 164 (rho = 0.01) and 165 (rho = 0.05).
    scenarios = load_grid(GRID_PATH)[163:165]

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
            select scenario_id, rep,
                   successes_control, total_control,
                   successes_treatment, total_treatment,
                   stopping_look, pooled_p_value
            from replications
            order by scenario_id, rep
            """
        ).fetchall()

    expected: list[tuple] = []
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
                rho=s.rho,
                seed=rng,
            )
            expected.append(
                (
                    s.scenario_id,
                    rep,
                    exp.successes_control,
                    exp.total_control,
                    exp.successes_treatment,
                    exp.total_treatment,
                    1,
                    None,
                )
            )

    assert rows == expected
