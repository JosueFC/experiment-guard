"""Moment checks comparing simulator counts against analytical probability theory."""

import math

import numpy as np
import pytest

from experimentguard.simulate import (
    simulate_binary_experiment,
    simulate_peeking_experiment,
)

# Off-grid settings (not in config/grid.yaml).
N_PER_ARM = 640
P0 = 0.30
LIFT = 0.10
P1 = P0 * (1.0 + LIFT)  # 0.33
CLUSTER_SIZE = 8
RHO = 0.10
LOSS = 0.03
DEFF = 1.0 + (CLUSTER_SIZE - 1) * RHO  # 1.7
R = 20_000

# Peeking single-batch settings.
N_LOOKS = 4
PEEK_LIFT = 1.5
PEEK_P1 = P0 * (1.0 + PEEK_LIFT)  # 0.75
B = N_PER_ARM / N_LOOKS  # 160.0


def _check_moments(
    values: np.ndarray,
    expected_mean: float,
    expected_var: float,
) -> None:
    """Assert sample mean and sample variance (ddof=1) match theory within 4 SE."""
    r = values.size
    mean_tol = 4.0 * math.sqrt(expected_var / r)
    rel_var_tol = 4.0 * math.sqrt(2.0 / (r - 1))

    sample_mean = float(np.mean(values))
    sample_var = float(np.var(values, ddof=1))

    assert sample_mean == pytest.approx(expected_mean, abs=mean_tol)
    assert sample_var == pytest.approx(expected_var, rel=rel_var_tol)


def test_single_look_no_loss_known_math():
    rng = np.random.default_rng(2301)

    n_trt = np.empty(R, dtype=float)
    ctrl_resid = np.empty(R, dtype=float)
    trt_resid = np.empty(R, dtype=float)

    for i in range(R):
        exp = simulate_binary_experiment(
            baseline_rate=P0,
            relative_lift=LIFT,
            n_per_arm=N_PER_ARM,
            cluster_size=CLUSTER_SIZE,
            treatment_loss=0.0,
            rho=RHO,
            seed=rng,
        )
        n_trt[i] = exp.total_treatment
        ctrl_resid[i] = exp.successes_control - P0 * exp.total_control
        trt_resid[i] = exp.successes_treatment - P1 * exp.total_treatment

    _check_moments(n_trt, N_PER_ARM, N_PER_ARM * CLUSTER_SIZE / 2.0)
    _check_moments(ctrl_resid, 0.0, N_PER_ARM * P0 * (1.0 - P0) * DEFF)
    _check_moments(trt_resid, 0.0, N_PER_ARM * P1 * (1.0 - P1) * DEFF)


def test_single_look_with_loss_known_math():
    rng = np.random.default_rng(2302)

    n_ctrl = np.empty(R, dtype=float)
    n_trt = np.empty(R, dtype=float)
    s_trt = np.empty(R, dtype=float)

    for i in range(R):
        exp = simulate_binary_experiment(
            baseline_rate=P0,
            relative_lift=LIFT,
            n_per_arm=N_PER_ARM,
            cluster_size=CLUSTER_SIZE,
            treatment_loss=LOSS,
            rho=RHO,
            seed=rng,
        )
        n_ctrl[i] = exp.total_control
        n_trt[i] = exp.total_treatment
        s_trt[i] = exp.successes_treatment

    # Loss must leave the control arm alone.
    _check_moments(n_ctrl, N_PER_ARM, N_PER_ARM * CLUSTER_SIZE / 2.0)

    expected_n_trt_mean = N_PER_ARM * (1.0 - LOSS)
    expected_n_trt_var = (
        N_PER_ARM * LOSS * (1.0 - LOSS)
        + ((1.0 - LOSS) ** 2) * N_PER_ARM * CLUSTER_SIZE / 2.0
    )
    _check_moments(n_trt, expected_n_trt_mean, expected_n_trt_var)

    expected_s_trt_mean = N_PER_ARM * P1
    expected_s_trt_var = (
        N_PER_ARM * P1 * (1.0 - P1) * DEFF + N_PER_ARM * CLUSTER_SIZE * (P1**2) / 2.0
    )
    _check_moments(s_trt, expected_s_trt_mean, expected_s_trt_var)


def test_loss_is_random_for_each_user():
    # With single users, each of the 2n people ends up as a kept treatment user
    # with probability (1 - loss) / 2, so the kept size is exactly binomial.
    loss = 0.30
    q = (1.0 - loss) / 2.0
    rng = np.random.default_rng(2304)

    n_trt = np.empty(R, dtype=float)
    for i in range(R):
        exp = simulate_binary_experiment(
            baseline_rate=P0,
            relative_lift=LIFT,
            n_per_arm=N_PER_ARM,
            treatment_loss=loss,
            seed=rng,
        )
        n_trt[i] = exp.total_treatment

    _check_moments(n_trt, 2 * N_PER_ARM * q, 2 * N_PER_ARM * q * (1.0 - q))


def test_one_peeking_batch_known_math():
    rng = np.random.default_rng(2303)

    n_ctrl = np.empty(R, dtype=float)
    n_trt = np.empty(R, dtype=float)
    ctrl_resid = np.empty(R, dtype=float)
    s_trt = np.empty(R, dtype=float)

    for i in range(R):
        res = simulate_peeking_experiment(
            baseline_rate=P0,
            relative_lift=PEEK_LIFT,
            n_per_arm=N_PER_ARM,
            n_looks=N_LOOKS,
            cluster_size=CLUSTER_SIZE,
            treatment_loss=LOSS,
            rho=RHO,
            seed=rng,
        )
        assert res.stopping_look == 1
        exp = res.experiment
        n_ctrl[i] = exp.total_control
        n_trt[i] = exp.total_treatment
        ctrl_resid[i] = exp.successes_control - P0 * exp.total_control
        s_trt[i] = exp.successes_treatment

    _check_moments(n_ctrl, B, B * CLUSTER_SIZE / 2.0)

    expected_n_trt_mean = B * (1.0 - LOSS)
    mean_tol = 4.0 * math.sqrt(
        (B * LOSS * (1.0 - LOSS) + ((1.0 - LOSS) ** 2) * B * CLUSTER_SIZE / 2.0) / R
    )
    assert float(np.mean(n_trt)) == pytest.approx(expected_n_trt_mean, abs=mean_tol)

    _check_moments(ctrl_resid, 0.0, B * P0 * (1.0 - P0) * DEFF)

    expected_s_trt_mean = B * PEEK_P1
    expected_s_trt_var = (
        B * PEEK_P1 * (1.0 - PEEK_P1) * DEFF + B * CLUSTER_SIZE * (PEEK_P1**2) / 2.0
    )
    _check_moments(s_trt, expected_s_trt_mean, expected_s_trt_var)
