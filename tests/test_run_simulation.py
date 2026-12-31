"""Tests for the simulation grid loader and runner rule."""

from collections import Counter
from pathlib import Path

import pytest
import yaml
from scipy.stats import norm
from scripts.run_simulation import GRID_PATH, load_grid


def _power_residual(n: int, p0: float, delta: float, power: float) -> float:
    """Normal-approximation residual for a two-sided alpha=0.05 z-test."""
    p1 = p0 + delta
    se1 = ((p0 * (1.0 - p0) + p1 * (1.0 - p1)) / n) ** 0.5
    z_alpha = norm.ppf(0.975)
    z_beta = norm.ppf(power)
    return delta - (z_alpha + z_beta) * se1


def test_grid_has_270_scenarios_and_expected_block_sizes():
    scenarios = load_grid(GRID_PATH)

    assert len(scenarios) == 270
    assert [s.scenario_id for s in scenarios] == list(range(1, 271))
    assert Counter(s.block for s in scenarios) == {
        "core": 27,
        "srm": 81,
        "peeking": 54,
        "correlation": 81,
        "combined": 27,
    }


@pytest.mark.parametrize(
    ("scenario_id", "block", "cluster_size", "treatment_loss", "n_looks", "rho"),
    [
        (1, "core", 1, 0.0, 1, 0.0),
        (28, "srm", 1, 0.005, 1, 0.0),
        (29, "srm", 1, 0.01, 1, 0.0),
        (30, "srm", 1, 0.02, 1, 0.0),
        (109, "peeking", 1, 0.0, 5, 0.0),
        (110, "peeking", 1, 0.0, 20, 0.0),
        (163, "correlation", 10, 0.0, 1, 0.0),
        (164, "correlation", 10, 0.0, 1, 0.01),
        (165, "correlation", 10, 0.0, 1, 0.05),
        (244, "combined", 10, 0.01, 5, 0.01),
    ],
)
def test_grid_failure_settings_for_every_block_and_level(
    scenario_id, block, cluster_size, treatment_loss, n_looks, rho
):
    s = load_grid(GRID_PATH)[scenario_id - 1]

    assert s.scenario_id == scenario_id
    assert s.block == block
    assert s.cluster_size == cluster_size
    assert s.treatment_loss == treatment_loss
    assert s.n_looks == n_looks
    assert s.rho == rho


def test_grid_nesting_order_spot_checks():
    by_id = {s.scenario_id: s for s in load_grid(GRID_PATH)}

    # Core (1-27): n slowest, then p0, then theta (null, d50, d80)
    assert (by_id[2].block, by_id[2].n_per_arm, by_id[2].p0, by_id[2].effect_key) == (
        "core",
        1_000,
        0.01,
        "d50",
    )
    assert (by_id[4].block, by_id[4].n_per_arm, by_id[4].p0, by_id[4].effect_key) == (
        "core",
        1_000,
        0.05,
        "null",
    )
    assert (
        by_id[10].block,
        by_id[10].n_per_arm,
        by_id[10].p0,
        by_id[10].effect_key,
    ) == (
        "core",
        10_000,
        0.01,
        "null",
    )

    # SRM (28-108): 3 treatment_loss levels fastest (0.005, 0.01, 0.02)
    assert (
        by_id[31].block,
        by_id[31].n_per_arm,
        by_id[31].p0,
        by_id[31].effect_key,
        by_id[31].treatment_loss,
    ) == ("srm", 1_000, 0.01, "d50", 0.005)

    # Last scenario in the grid
    assert (
        by_id[270].block,
        by_id[270].n_per_arm,
        by_id[270].p0,
        by_id[270].effect_key,
    ) == ("combined", 100_000, 0.20, "d80")


def test_grid_deltas_solve_power_equation_with_exact_quantiles():
    for s in load_grid(GRID_PATH):
        if s.effect_key == "null":
            assert s.theta == 0.0
            continue
        power = 0.5 if s.effect_key == "d50" else 0.8
        residual = _power_residual(s.n_per_arm, s.p0, s.theta, power)
        assert abs(residual) < 1e-10


def test_load_grid_rejects_changed_effects_table_value(tmp_path: Path):
    data = yaml.safe_load(GRID_PATH.read_text(encoding="utf-8"))
    data["effects"][1000][0.01]["d50"] += 0.0001
    bad_path = tmp_path / "bad_grid.yaml"
    bad_path.write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(ValueError, match="effects table mismatch"):
        load_grid(bad_path)


def test_grid_relative_lift_maps_back_to_theta():
    for s in load_grid(GRID_PATH):
        reconstructed = s.p0 * (1.0 + s.relative_lift) - s.p0
        assert reconstructed == pytest.approx(s.theta, abs=1e-12)


def test_grid_has_189_runnable_scenarios():
    scenarios = load_grid(GRID_PATH)
    runnable = [s for s in scenarios if s.runnable]

    assert len(runnable) == 189
    # Correlation runnable scenarios are every third one: 163, 166, ..., 241.
    corr_ids = [s.scenario_id for s in runnable if s.block == "correlation"]
    assert corr_ids == list(range(163, 244, 3))
