"""Tests for simulate_peeking_experiment."""

import math

import numpy as np
import pytest

from experimentguard.proportions import two_proportion_ztest
from experimentguard.simulate import (
    SimulatedExperiment,
    simulate_binary_experiment,
    simulate_peeking_experiment,
)


def test_one_look_matches_simulate_binary_experiment():
    baseline_rate = 0.2
    relative_lift = 0.1
    n_per_arm = 1_000

    single = simulate_binary_experiment(
        baseline_rate=baseline_rate,
        relative_lift=relative_lift,
        n_per_arm=n_per_arm,
        seed=42,
    )
    peeking = simulate_peeking_experiment(
        baseline_rate=baseline_rate,
        relative_lift=relative_lift,
        n_per_arm=n_per_arm,
        n_looks=1,
        seed=42,
    )

    assert peeking.experiment == single
    assert peeking.stopping_look == 1
    assert peeking.nonfinite_looks == 0


def test_replay_five_looks_across_200_seeds():
    baseline_rate = 0.2
    relative_lift = 0.1
    n_per_arm = 1_000
    n_looks = 5
    target_rate = baseline_rate * (1 + relative_lift)
    batch_size = 2 * n_per_arm // n_looks

    stopped_early = False
    reached_final = False

    for seed in range(200):
        rng = np.random.default_rng(seed)
        s_ctrl = n_ctrl = s_trt = n_trt = 0
        expected_stop = n_looks
        expected_exp = None
        expected_nonfinite = 0
        stopped = False

        for look in range(1, n_looks + 1):
            b_trt = int(rng.binomial(batch_size, 0.5))
            b_ctrl = batch_size - b_trt
            b_s_ctrl = int(rng.binomial(b_ctrl, baseline_rate))
            b_s_trt = int(rng.binomial(b_trt, target_rate))

            if stopped:
                continue

            n_ctrl += b_ctrl
            n_trt += b_trt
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

        result = simulate_peeking_experiment(
            baseline_rate=baseline_rate,
            relative_lift=relative_lift,
            n_per_arm=n_per_arm,
            n_looks=n_looks,
            seed=seed,
        )

        assert result.experiment == expected_exp
        assert result.stopping_look == expected_stop
        assert result.nonfinite_looks == expected_nonfinite

        if result.stopping_look < n_looks:
            stopped_early = True
        else:
            reached_final = True

    assert stopped_early
    assert reached_final


def test_all_looks_are_drawn_even_when_stopping_early():
    baseline_rate = 0.2
    relative_lift = 0.5  # strong lift so it stops before look 5
    n_per_arm = 1_000
    n_looks = 5
    target_rate = baseline_rate * (1 + relative_lift)
    batch_size = 2 * n_per_arm // n_looks

    rng_actual = np.random.default_rng(7)
    result = simulate_peeking_experiment(
        baseline_rate=baseline_rate,
        relative_lift=relative_lift,
        n_per_arm=n_per_arm,
        n_looks=n_looks,
        seed=rng_actual,
    )
    assert result.stopping_look < n_looks

    rng_expected = np.random.default_rng(7)
    for _ in range(n_looks):
        b_trt = int(rng_expected.binomial(batch_size, 0.5))
        b_ctrl = batch_size - b_trt
        rng_expected.binomial(b_ctrl, baseline_rate)
        rng_expected.binomial(b_trt, target_rate)

    assert rng_actual.random() == rng_expected.random()


def test_no_testable_look_stops_at_final_look_with_all_nonfinite():
    # Two users per batch, so an arm is often empty, and no one converts.
    for seed in range(50):
        result = simulate_peeking_experiment(
            baseline_rate=1e-12,
            relative_lift=0.0,
            n_per_arm=5,
            n_looks=5,
            seed=seed,
        )

        assert result.stopping_look == 5
        assert result.nonfinite_looks == 5


@pytest.mark.parametrize(
    ("n_per_arm", "n_looks"),
    [
        (100, 0),
        (100, -1),
        (100, 3),  # 2 * 100 = 200 is not divisible by 3
    ],
)
def test_bad_n_looks_raises_value_error(n_per_arm: int, n_looks: int):
    with pytest.raises(ValueError):
        simulate_peeking_experiment(
            baseline_rate=0.2,
            relative_lift=0.0,
            n_per_arm=n_per_arm,
            n_looks=n_looks,
            seed=0,
        )


@pytest.mark.parametrize(
    ("baseline_rate", "relative_lift"),
    [(0.0, 0.0), (1.0, 0.0), (0.2, -1.0), (0.6, 1.0)],
)
def test_bad_rates_raise_value_error(baseline_rate: float, relative_lift: float):
    with pytest.raises(ValueError):
        simulate_peeking_experiment(
            baseline_rate=baseline_rate,
            relative_lift=relative_lift,
            n_per_arm=100,
            n_looks=5,
            seed=0,
        )
