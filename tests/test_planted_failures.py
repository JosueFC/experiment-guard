"""Tests for planted failures: treatment_loss, simulate_conversion_log, cluster_size."""

import dataclasses
import math

import numpy as np
import pytest

from experimentguard.dataquality import duplicate_event_check
from experimentguard.dispersion import count_dispersion_test
from experimentguard.simulate import (
    SimulatedExperiment,
    simulate_binary_experiment,
    simulate_conversion_log,
)
from experimentguard.srm import srm_check


def _dispersion_flagged(experiments):
    return count_dispersion_test(
        [experiment.total_control for experiment in experiments],
        [experiment.total_treatment for experiment in experiments],
    ).flagged


# --- treatment_loss ----------------------------------------------------------


def test_treatment_loss_zero_equals_the_default():
    without_arg = simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.0,
        n_per_arm=1_000,
        seed=42,
    )
    with_zero = simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.0,
        n_per_arm=1_000,
        treatment_loss=0.0,
        seed=42,
    )

    assert with_zero == without_arg


def test_treatment_loss_zero_uses_no_extra_random_numbers():
    # Otherwise every later result from a shared generator would change.
    rng = np.random.default_rng(42)
    simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.0,
        n_per_arm=1_000,
        treatment_loss=0.0,
        seed=rng,
    )

    by_hand = np.random.default_rng(42)
    n_treatment = by_hand.binomial(2_000, 0.5)
    by_hand.binomial(2_000 - n_treatment, 0.10)
    by_hand.binomial(n_treatment, 0.10)

    assert rng.random() == by_hand.random()


def test_treatment_loss_changes_only_the_treatment_total():
    settings = {
        "baseline_rate": 0.10,
        "relative_lift": 0.0,
        "n_per_arm": 1_000,
        "seed": 43,
    }
    healthy = simulate_binary_experiment(**settings)
    broken = simulate_binary_experiment(**settings, treatment_loss=0.10)

    assert broken.total_treatment < healthy.total_treatment
    assert (
        dataclasses.replace(broken, total_treatment=healthy.total_treatment) == healthy
    )


def test_number_of_lost_users_is_random():
    # Amendment 1, change 1: Binomial(N_T, loss), so Binomial(2n, loss / 2) overall.
    rng = np.random.default_rng(44)
    lost = [
        2_000 - experiment.total_control - experiment.total_treatment
        for experiment in (
            simulate_binary_experiment(
                baseline_rate=0.10,
                relative_lift=0.0,
                n_per_arm=1_000,
                treatment_loss=0.10,
                seed=rng,
            )
            for _ in range(4_000)
        )
    ]

    # Mean 100 and variance 2,000 * 0.05 * 0.95 = 95.
    assert np.mean(lost) == pytest.approx(100, abs=4 * np.sqrt(95 / 4_000))
    assert np.var(lost, ddof=1) == pytest.approx(95, rel=0.1)


def test_treatment_loss_five_percent_is_flagged_by_srm():
    exp = simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.0,
        n_per_arm=100_000,
        treatment_loss=0.05,
        seed=101,
    )

    assert srm_check((exp.total_control, exp.total_treatment)).flagged is True


def test_treatment_loss_ten_percent_inflates_only_treatment_rate():
    exp = simulate_binary_experiment(
        baseline_rate=0.10,
        relative_lift=0.0,
        n_per_arm=100_000,
        treatment_loss=0.10,
        seed=102,
    )

    control_rate = exp.successes_control / exp.total_control
    treatment_rate = exp.successes_treatment / exp.total_treatment
    # Losing 10% of treatment users from non-converters: 0.10 / (1 - 0.10) = 0.1111...
    assert control_rate == pytest.approx(0.10, abs=0.005)
    assert treatment_rate == pytest.approx(0.10 / 0.90, abs=0.005)


def test_treatment_loss_exceeding_non_converters_leaves_only_converters():
    # With baseline_rate=0.80, only ~20% are non-converters; losing 50% of all
    # treatment users asks to drop more non-converters than exist.
    exp = simulate_binary_experiment(
        baseline_rate=0.80,
        relative_lift=0.0,
        n_per_arm=1_000,
        treatment_loss=0.50,
        seed=103,
    )

    assert exp.total_treatment == exp.successes_treatment
    assert exp.total_treatment >= 0
    assert exp.successes_treatment >= 0


@pytest.mark.parametrize("bad_loss", [-0.1, 1.01, float("nan"), float("inf")])
def test_treatment_loss_invalid_raises_value_error(bad_loss):
    with pytest.raises(ValueError, match="treatment_loss"):
        simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.0,
            n_per_arm=100,
            treatment_loss=bad_loss,
            seed=104,
        )


# --- simulate_conversion_log -------------------------------------------------


def test_conversion_log_duplicate_rate_zero_has_unique_ids_across_arms():
    exp = SimulatedExperiment(
        successes_control=12,
        total_control=100,
        successes_treatment=15,
        total_treatment=100,
    )

    log = simulate_conversion_log(exp, duplicate_rate=0.0, seed=201)

    assert len(log.control_event_ids) == 12
    assert len(log.treatment_event_ids) == 15
    all_ids = log.control_event_ids + log.treatment_event_ids
    assert len(set(all_ids)) == 27
    assert all(type(event_id) is int for event_id in all_ids)


def test_conversion_log_duplicate_rate_one_logs_every_id_twice():
    exp = SimulatedExperiment(
        successes_control=10,
        total_control=100,
        successes_treatment=8,
        total_treatment=100,
    )

    log = simulate_conversion_log(exp, duplicate_rate=1.0, seed=202)
    all_ids = log.control_event_ids + log.treatment_event_ids

    assert len(all_ids) == 36
    assert duplicate_event_check(all_ids).n_duplicate_events == 18
    assert duplicate_event_check(all_ids).n_duplicated_ids == 18
    assert duplicate_event_check(all_ids).share == pytest.approx(0.5)


def test_conversion_log_duplicate_rate_point_two_matches_one_sixth_share():
    exp = SimulatedExperiment(
        successes_control=5_000,
        total_control=50_000,
        successes_treatment=5_000,
        total_treatment=50_000,
    )

    log = simulate_conversion_log(exp, duplicate_rate=0.2, seed=203)
    all_ids = log.control_event_ids + log.treatment_event_ids
    result = duplicate_event_check(all_ids)

    expected_share = 0.2 / 1.2
    # MCSE is bounded by sqrt(p*(1-p)/10_000) ~ 0.0037; 4*MCSE ~ 0.015.
    mcse = math.sqrt(expected_share * (1.0 - expected_share) / 10_000)
    assert abs(result.share - expected_share) <= 4 * mcse


def test_conversion_log_plants_the_same_rate_in_both_arms_at_random():
    exp = SimulatedExperiment(
        successes_control=5_000,
        total_control=50_000,
        successes_treatment=5_000,
        total_treatment=50_000,
    )

    log = simulate_conversion_log(exp, duplicate_rate=0.2, seed=205)

    for event_ids in (log.control_event_ids, log.treatment_event_ids):
        repeated = np.unique(event_ids, return_counts=True)[1] == 2
        # The SD is 28.3 for the whole arm and 20 for its first half.
        assert abs(repeated.sum() - 1_000) <= 4 * 28.3
        assert abs(repeated[:2_500].sum() - 500) <= 4 * 20


def test_conversion_log_is_reproducible():
    exp = SimulatedExperiment(
        successes_control=100,
        total_control=1_000,
        successes_treatment=100,
        total_treatment=1_000,
    )

    first = simulate_conversion_log(exp, duplicate_rate=0.5, seed=206)

    assert simulate_conversion_log(exp, duplicate_rate=0.5, seed=206) == first
    assert simulate_conversion_log(exp, duplicate_rate=0.5, seed=207) != first


@pytest.mark.parametrize("bad_rate", [-0.1, 1.01, float("nan"), float("inf")])
def test_conversion_log_invalid_duplicate_rate_raises_value_error(bad_rate):
    exp = SimulatedExperiment(
        successes_control=10,
        total_control=100,
        successes_treatment=10,
        total_treatment=100,
    )

    with pytest.raises(ValueError, match="duplicate_rate"):
        simulate_conversion_log(exp, duplicate_rate=bad_rate, seed=204)


# --- cluster_size ------------------------------------------------------------


def test_cluster_size_ten_is_flagged_by_count_dispersion_test():
    clustered = [
        simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.0,
            n_per_arm=1_000,
            cluster_size=10,
            seed=300 + i,
        )
        for i in range(20)
    ]
    independent = [
        simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.0,
            n_per_arm=1_000,
            cluster_size=1,
            seed=400 + i,
        )
        for i in range(20)
    ]

    assert _dispersion_flagged(clustered) is True
    assert _dispersion_flagged(independent) is False
