"""Tests for combined peeking, clusters, outcome correlation, and treatment loss."""

import math

import numpy as np
import pytest

from experimentguard.proportions import two_proportion_ztest
from experimentguard.simulate import (
    PeekingExperiment,
    SimulatedExperiment,
    simulate_peeking_experiment,
)


def test_old_draws_unchanged_with_default_settings():
    res_7 = simulate_peeking_experiment(
        baseline_rate=0.2,
        relative_lift=0.1,
        n_per_arm=1_000,
        n_looks=5,
        seed=7,
    )
    res_42 = simulate_peeking_experiment(
        baseline_rate=0.2,
        relative_lift=0.1,
        n_per_arm=1_000,
        n_looks=5,
        seed=42,
    )

    assert res_7 == PeekingExperiment(
        experiment=SimulatedExperiment(
            successes_control=221,
            total_control=1030,
            successes_treatment=195,
            total_treatment=970,
        ),
        stopping_look=5,
        nonfinite_looks=0,
    )
    assert res_42 == PeekingExperiment(
        experiment=SimulatedExperiment(
            successes_control=207,
            total_control=1001,
            successes_treatment=214,
            total_treatment=999,
        ),
        stopping_look=5,
        nonfinite_looks=0,
    )


def test_replay_combined_over_50_seeds():
    baseline_rate = 0.2
    relative_lift = 0.1
    target_rate = baseline_rate * (1.0 + relative_lift)
    n_per_arm = 1_000
    n_looks = 5
    cluster_size = 10
    rho = 0.05
    treatment_loss = 0.05

    clusters_per_look = (2 * n_per_arm) // (cluster_size * n_looks)
    conc = (1.0 - rho) / rho
    p_loss_nonconv = treatment_loss / (1.0 - target_rate)

    for seed in range(50):
        rng = np.random.default_rng(seed)
        s_ctrl = n_ctrl = s_trt = n_trt = 0
        expected_stop = n_looks
        expected_exp = None
        expected_nonfinite = 0
        stopped = False

        for look in range(1, n_looks + 1):
            k_trt = int(rng.binomial(clusters_per_look, 0.5))
            k_ctrl = clusters_per_look - k_trt

            q_ctrl = rng.beta(
                baseline_rate * conc, (1.0 - baseline_rate) * conc, size=k_ctrl
            )
            b_s_ctrl = int(rng.binomial(cluster_size, q_ctrl).sum())

            q_trt = rng.beta(target_rate * conc, (1.0 - target_rate) * conc, size=k_trt)
            b_s_trt = int(rng.binomial(cluster_size, q_trt).sum())

            b_n_ctrl = k_ctrl * cluster_size
            b_n_trt = k_trt * cluster_size

            non_conv = b_n_trt - b_s_trt
            lost = int(rng.binomial(non_conv, p_loss_nonconv))
            b_n_trt -= lost

            if stopped:
                continue

            n_ctrl += b_n_ctrl
            n_trt += b_n_trt
            s_ctrl += b_s_ctrl
            s_trt += b_s_trt

            if n_ctrl == 0 or n_trt == 0:
                p_value = math.nan
            else:
                p_value = two_proportion_ztest(
                    successes_control=s_ctrl,
                    total_control=n_ctrl,
                    successes_treatment=s_trt,
                    total_treatment=n_trt,
                ).p_value

            if not math.isfinite(p_value):
                expected_nonfinite += 1
            elif p_value < 0.05:
                expected_stop = look
                expected_exp = SimulatedExperiment(
                    successes_control=s_ctrl,
                    total_control=n_ctrl,
                    successes_treatment=s_trt,
                    total_treatment=n_trt,
                )
                stopped = True

        if expected_exp is None:
            expected_exp = SimulatedExperiment(
                successes_control=s_ctrl,
                total_control=n_ctrl,
                successes_treatment=s_trt,
                total_treatment=n_trt,
            )

        actual = simulate_peeking_experiment(
            baseline_rate=baseline_rate,
            relative_lift=relative_lift,
            n_per_arm=n_per_arm,
            n_looks=n_looks,
            cluster_size=cluster_size,
            treatment_loss=treatment_loss,
            rho=rho,
            seed=seed,
        )

        assert actual == PeekingExperiment(
            experiment=expected_exp,
            stopping_look=expected_stop,
            nonfinite_looks=expected_nonfinite,
        )


def test_loss_theory_removes_only_treatment_non_converters():
    n_reps = 2_000
    totals = []
    rates = []

    for i in range(n_reps):
        res = simulate_peeking_experiment(
            baseline_rate=0.2,
            relative_lift=0.0,
            n_per_arm=1_000,
            n_looks=1,
            cluster_size=1,
            treatment_loss=0.1,
            rho=0.0,
            seed=10_000 + i,
        )
        exp = res.experiment
        totals.append(exp.total_treatment)
        rates.append(exp.successes_treatment / exp.total_treatment)

    mean_total = float(np.mean(totals))
    mean_rate = float(np.mean(rates))

    assert mean_total == pytest.approx(900.0, abs=5.0)
    assert mean_rate == pytest.approx(0.2 / 0.9, abs=0.003)


def test_all_looks_are_drawn_with_clusters_rho_and_loss_on_early_stop():
    baseline_rate = 0.2
    relative_lift = 0.5  # strong lift so it stops before look 5
    target_rate = baseline_rate * (1.0 + relative_lift)
    n_per_arm = 1_000
    n_looks = 5
    cluster_size = 10
    rho = 0.05
    treatment_loss = 0.05

    clusters_per_look = (2 * n_per_arm) // (cluster_size * n_looks)
    conc = (1.0 - rho) / rho
    p_loss_nonconv = treatment_loss / (1.0 - target_rate)

    rng_actual = np.random.default_rng(7)
    result = simulate_peeking_experiment(
        baseline_rate=baseline_rate,
        relative_lift=relative_lift,
        n_per_arm=n_per_arm,
        n_looks=n_looks,
        cluster_size=cluster_size,
        treatment_loss=treatment_loss,
        rho=rho,
        seed=rng_actual,
    )
    assert result.stopping_look < n_looks

    rng_expected = np.random.default_rng(7)
    for _ in range(n_looks):
        k_trt = int(rng_expected.binomial(clusters_per_look, 0.5))
        k_ctrl = clusters_per_look - k_trt

        q_ctrl = rng_expected.beta(
            baseline_rate * conc, (1.0 - baseline_rate) * conc, size=k_ctrl
        )
        rng_expected.binomial(cluster_size, q_ctrl).sum()

        q_trt = rng_expected.beta(
            target_rate * conc, (1.0 - target_rate) * conc, size=k_trt
        )
        b_s_trt = int(rng_expected.binomial(cluster_size, q_trt).sum())

        non_conv = k_trt * cluster_size - b_s_trt
        rng_expected.binomial(non_conv, p_loss_nonconv)

    assert rng_actual.random() == rng_expected.random()


@pytest.mark.parametrize(
    (
        "baseline_rate",
        "relative_lift",
        "n_per_arm",
        "n_looks",
        "cluster_size",
        "treatment_loss",
        "rho",
    ),
    [
        (
            0.2,
            0.0,
            150,
            20,
            10,
            0.0,
            0.0,
        ),  # 15 users per look can't form whole clusters of 10
        (0.2, 0.0, 1_000, 5, 1, 0.0, 1.0),  # rho = 1.0
        (0.2, 0.0, 1_000, 5, 1, 0.0, float("nan")),  # rho = NaN
        (0.2, 0.0, 1_000, 5, 1, -0.1, 0.0),  # negative treatment_loss
        (
            0.5,
            0.8,
            1_000,
            5,
            1,
            0.2,
            0.0,
        ),  # loss probability = 0.2 / (1 - 0.9) = 2.0 > 1
    ],
)
def test_bad_inputs_raise_value_error(
    baseline_rate: float,
    relative_lift: float,
    n_per_arm: int,
    n_looks: int,
    cluster_size: int,
    treatment_loss: float,
    rho: float,
):
    with pytest.raises(ValueError):
        simulate_peeking_experiment(
            baseline_rate=baseline_rate,
            relative_lift=relative_lift,
            n_per_arm=n_per_arm,
            n_looks=n_looks,
            cluster_size=cluster_size,
            treatment_loss=treatment_loss,
            rho=rho,
            seed=0,
        )
