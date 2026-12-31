"""Tests for within-cluster outcome correlation (rho) in simulate_binary_experiment."""

import numpy as np
import pytest

from experimentguard.simulate import SimulatedExperiment, simulate_binary_experiment


def test_rho_zero_matches_printed_counts():
    no_loss = simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.20,
        n_per_arm=1_000,
        cluster_size=10,
        treatment_loss=0.0,
        rho=0.0,
        seed=42,
    )
    with_loss = simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.20,
        n_per_arm=1_000,
        cluster_size=10,
        treatment_loss=0.01,
        rho=0.0,
        seed=42,
    )

    assert no_loss == SimulatedExperiment(
        successes_control=84,
        total_control=970,
        successes_treatment=119,
        total_treatment=1030,
    )
    assert with_loss == SimulatedExperiment(
        successes_control=84,
        total_control=970,
        successes_treatment=119,
        total_treatment=1021,
    )


def test_rho_positive_replays_exact_draw_order_over_several_seeds():
    baseline_rate = 0.20
    relative_lift = 0.25
    target_rate = baseline_rate * (1.0 + relative_lift)
    n_per_arm = 1_000
    m = 10
    rho = 0.05
    loss = 0.02

    for seed in range(20):
        rng = np.random.default_rng(seed)
        total_clusters = (2 * n_per_arm) // m
        k_trt = int(rng.binomial(total_clusters, 0.5))
        k_ctrl = total_clusters - k_trt

        conc = (1.0 - rho) / rho
        q_ctrl = rng.beta(
            baseline_rate * conc, (1.0 - baseline_rate) * conc, size=k_ctrl
        )
        s_ctrl = int(rng.binomial(m, q_ctrl).sum())

        q_trt = rng.beta(target_rate * conc, (1.0 - target_rate) * conc, size=k_trt)
        s_trt = int(rng.binomial(m, q_trt).sum())

        n_trt = k_trt * m
        n_ctrl = k_ctrl * m
        lost = int(rng.binomial(n_trt, loss))
        n_trt -= min(lost, n_trt - s_trt)

        actual = simulate_binary_experiment(
            baseline_rate=baseline_rate,
            relative_lift=relative_lift,
            n_per_arm=n_per_arm,
            cluster_size=m,
            treatment_loss=loss,
            rho=rho,
            seed=seed,
        )

        assert actual == SimulatedExperiment(
            successes_control=s_ctrl,
            total_control=n_ctrl,
            successes_treatment=s_trt,
            total_treatment=n_trt,
        )


def test_rho_positive_matches_theoretical_design_effect_variance():
    baseline_rate = 0.20
    n_per_arm = 1_000
    m = 10
    rho = 0.5
    n_reps = 4_000

    rates = []
    for i in range(n_reps):
        exp = simulate_binary_experiment(
            baseline_rate=baseline_rate,
            relative_lift=0.0,
            n_per_arm=n_per_arm,
            cluster_size=m,
            rho=rho,
            seed=10_000 + i,
        )
        rates.append(exp.successes_control / exp.total_control)

    rates_arr = np.asarray(rates)
    mean_rate = float(rates_arr.mean())
    var_rate = float(rates_arr.var(ddof=1))

    # DEFF = 1 + (10 - 1) * 0.5 = 5.5
    expected_var = (baseline_rate * (1.0 - baseline_rate) / n_per_arm) * 5.5
    assert mean_rate == pytest.approx(baseline_rate, abs=0.003)
    assert var_rate == pytest.approx(expected_var, rel=0.10)


@pytest.mark.parametrize("bad_rho", [-0.01, 1.0, float("nan")])
def test_bad_rho_raises_value_error(bad_rho: float):
    with pytest.raises(ValueError, match="rho"):
        simulate_binary_experiment(
            baseline_rate=0.20,
            relative_lift=0.0,
            n_per_arm=100,
            cluster_size=10,
            rho=bad_rho,
            seed=0,
        )


def test_rho_positive_with_treatment_rate_one_raises_value_error():
    # target_rate = 0.5 * (1 + 1.0) = 1.0 -> Beta second parameter would be 0.
    with pytest.raises(ValueError):
        simulate_binary_experiment(
            baseline_rate=0.50,
            relative_lift=1.0,
            n_per_arm=100,
            cluster_size=10,
            rho=0.05,
            seed=0,
        )
