"""Tests for simulated binary A/B experiments."""

import dataclasses
import math

import numpy as np
import pytest

from experimentguard.power import sample_size_two_proportions
from experimentguard.proportions import two_proportion_ztest
from experimentguard.simulate import SimulatedExperiment, simulate_binary_experiment

# Contract for src/experimentguard/simulate.py:
#   @dataclass(frozen=True, slots=True)
#   class SimulatedExperiment:
#       successes_control: int
#       total_control: int
#       successes_treatment: int
#       total_treatment: int
#
#   simulate_binary_experiment(
#       *,
#       baseline_rate: float,
#       relative_lift: float,
#       n_per_arm: int,
#       cluster_size: int = 1,
#       seed: int | np.random.Generator | None = None,
#   ) -> SimulatedExperiment
#
#   treatment_rate = baseline_rate * (1 + relative_lift); valid range is
#   0 < treatment_rate <= 1 (relative_lift <= -1 or treatment_rate > 1 raises).
#   Counts and totals are plain Python ints (not NumPy integers).
#
#   Draw order is part of what a seed means: treatment arm size
#   (rng.binomial(2 * n_per_arm // cluster_size, 0.5) * cluster_size), then
#   control conversions, then treatment conversions. Changing the order or
#   method changes every fixed-seed result.
#
#   Error messages (matched as regular expressions below):
#       "baseline_rate must be between 0 and 1"
#       "relative_lift must be greater than -1"   (also for nan and inf, e.g.
#           "relative_lift must be greater than -1 and finite": inf > -1 is true,
#           so it needs its own finiteness check with this wording)
#       "target rate ... must be at most 1"        (treatment_rate > 1)
#       "n_per_arm must be a positive integer" (zero, negative, float and bool
#           all raise; same wording for cluster_size)
#       "divisible" (2 * n_per_arm not divisible by cluster_size)

BASE = {
    "baseline_rate": 0.10,
    "relative_lift": 0.20,
    "n_per_arm": 1_000,
}


# --- Seeding behavior --------------------------------------------------------


def test_same_int_seed_gives_identical_experiment():
    first = simulate_binary_experiment(**BASE, seed=42)
    second = simulate_binary_experiment(**BASE, seed=42)

    assert isinstance(first, SimulatedExperiment)
    assert dataclasses.is_dataclass(first)
    assert first == second
    with pytest.raises(dataclasses.FrozenInstanceError):
        first.successes_control = 0  # type: ignore[misc]


def test_reusing_generator_advances_stream():
    rng = np.random.default_rng(42)

    first = simulate_binary_experiment(**BASE, seed=rng)
    second = simulate_binary_experiment(**BASE, seed=rng)

    assert (first.successes_control, first.successes_treatment) != (
        second.successes_control,
        second.successes_treatment,
    )


def test_different_seeds_give_different_experiments():
    # The only test that fails if an int seed is ignored: the same-seed test
    # passes trivially when every call uses one fixed seed. Seeds 42 and 43 were
    # picked once; the chance of a coincidental match is about 0.07%.
    first = simulate_binary_experiment(**BASE, seed=42)
    second = simulate_binary_experiment(**BASE, seed=43)

    assert (first.successes_control, first.successes_treatment) != (
        second.successes_control,
        second.successes_treatment,
    )


@pytest.mark.parametrize("cluster_size", [1, 10])
def test_draw_order_is_size_then_control_then_treatment(cluster_size):
    rng = np.random.default_rng(42)
    total_users = 2 * BASE["n_per_arm"]
    n_treatment = int(rng.binomial(total_users // cluster_size, 0.5)) * cluster_size
    n_control = total_users - n_treatment
    baseline_rate = BASE["baseline_rate"]
    treatment_rate = baseline_rate * (1 + BASE["relative_lift"])
    x_control = int(rng.binomial(n_control, baseline_rate))
    x_treatment = int(rng.binomial(n_treatment, treatment_rate))

    expected = SimulatedExperiment(
        successes_control=x_control,
        total_control=n_control,
        successes_treatment=x_treatment,
        total_treatment=n_treatment,
    )
    actual = simulate_binary_experiment(**BASE, cluster_size=cluster_size, seed=42)

    assert actual == expected


# --- Output contract and types -----------------------------------------------


def test_counts_are_plain_ints_in_bounds_and_feed_ztest():
    exp = simulate_binary_experiment(**BASE, seed=42)

    for value in dataclasses.asdict(exp).values():
        assert type(value) is int

    assert exp.total_control + exp.total_treatment == 2 * BASE["n_per_arm"]
    assert 0 <= exp.successes_control <= exp.total_control
    assert 0 <= exp.successes_treatment <= exp.total_treatment

    # Field names must match two_proportion_ztest directly.
    res = two_proportion_ztest(**dataclasses.asdict(exp), alpha=0.05)
    assert 0.0 <= res.p_value <= 1.0


def test_target_rate_of_exactly_one_is_valid():
    exp = simulate_binary_experiment(
        baseline_rate=0.50,
        relative_lift=1.0,
        n_per_arm=100,
        seed=42,
    )

    assert exp.successes_treatment == exp.total_treatment
    assert 0 <= exp.successes_control <= exp.total_control


# --- Random assignment -------------------------------------------------------


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_arm_sizes_add_to_twice_n_per_arm(seed):
    exp = simulate_binary_experiment(**BASE, seed=seed)

    assert exp.total_control + exp.total_treatment == 2 * BASE["n_per_arm"]


def test_treatment_count_mean_and_variance_match_binomial():
    # Each experiment flips 2 * n_per_arm fair coins, so total_treatment follows
    # Binomial(2 * n_per_arm, 0.5): mean = 1,000 and variance = 500.
    # Over N = 10,000 runs:
    #   SE(mean) = sqrt(500 / 10_000) = 0.2236  -> 4 SE ~ 0.89 (abs=0.9)
    #   SE(var)  = 500 * sqrt(2 / 9_999) = 7.07 -> 4 SE ~ 28.3 (abs=28)
    # Seed fixed once prior to running; same re-seeding rule as the A/A test.
    n_sims = 10_000
    rng = np.random.default_rng(42)

    treatment_totals = np.empty(n_sims, dtype=int)
    for i in range(n_sims):
        exp = simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.20,
            n_per_arm=1_000,
            seed=rng,
        )
        treatment_totals[i] = exp.total_treatment

    assert np.mean(treatment_totals) == pytest.approx(1_000, abs=0.9, rel=0)
    assert np.var(treatment_totals, ddof=1) == pytest.approx(500, abs=28, rel=0)


def test_clustered_treatment_count_mean_and_variance_match_binomial():
    # With n_per_arm = 1,000 and cluster_size = 10, 200 fair coin flips assign
    # clusters of 10 users: K ~ Binomial(200, 0.5), N_t = 10 * K.
    #   E[N_t]   = 10 * 100 = 1,000
    #   Var(N_t) = 10^2 * 50 = 5,000 (10x the unclustered variance of 500)
    # Over N = 10,000 runs:
    #   SE(mean) = sqrt(5_000 / 10_000) = 0.7071 -> 4 SE ~ 2.83 (abs=2.9)
    #   SE(var)  = 5_000 * sqrt(2 / 9_999) = 70.71 -> 4 SE ~ 282.9 (abs=283)
    # Seed fixed once prior to running; same re-seeding rule as the A/A test.
    n_sims = 10_000
    cluster_size = 10
    rng = np.random.default_rng(42)

    treatment_totals = np.empty(n_sims, dtype=int)
    for i in range(n_sims):
        exp = simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.20,
            n_per_arm=1_000,
            cluster_size=cluster_size,
            seed=rng,
        )
        assert exp.total_treatment % cluster_size == 0
        treatment_totals[i] = exp.total_treatment

    assert np.mean(treatment_totals) == pytest.approx(1_000, abs=2.9, rel=0)
    assert np.var(treatment_totals, ddof=1) == pytest.approx(5_000, abs=283, rel=0)


# --- Large-n accuracy check --------------------------------------------------


def test_large_n_observed_rates_within_5_se():
    # At n = 1,000,000: SE(0.10) = 0.000300, SE(0.12) = 0.000325.
    # 5 SE gives P(|Z| > 5) = 5.7e-7 per arm (~1.15e-6 combined), while
    # additive lift (0.30) is ~554 SE away and swapped/zero lift is >60 SE away.
    n = 1_000_000
    p0 = 0.10
    relative_lift = 0.20
    p1 = p0 * (1 + relative_lift)

    exp = simulate_binary_experiment(
        baseline_rate=p0,
        relative_lift=relative_lift,
        n_per_arm=n,
        seed=42,
    )

    se0 = math.sqrt(p0 * (1 - p0) / n)
    se1 = math.sqrt(p1 * (1 - p1) / n)
    obs0 = exp.successes_control / exp.total_control
    obs1 = exp.successes_treatment / exp.total_treatment

    assert obs0 == pytest.approx(p0, abs=5 * se0, rel=0)
    assert obs1 == pytest.approx(p1, abs=5 * se1, rel=0)


# --- Invalid input -----------------------------------------------------------


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"baseline_rate": 0.0}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": 1.0}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": -0.1}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": 1.2}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": math.nan}, "baseline_rate must be between 0 and 1"),
        ({"relative_lift": -1.0}, "relative_lift must be greater than -1"),
        ({"relative_lift": -1.5}, "relative_lift must be greater than -1"),
        ({"relative_lift": math.nan}, "relative_lift must be greater than -1"),
        ({"relative_lift": math.inf}, "relative_lift must be greater than -1"),
        ({"baseline_rate": 0.9, "relative_lift": 0.2}, "target rate"),
        ({"baseline_rate": 0.5, "relative_lift": 1.1}, "target rate"),
        ({"n_per_arm": 0}, "n_per_arm must be a positive integer"),
        ({"n_per_arm": -50}, "n_per_arm must be a positive integer"),
        ({"n_per_arm": 100.0}, "n_per_arm must be a positive integer"),
        ({"n_per_arm": True}, "n_per_arm must be a positive integer"),
        ({"cluster_size": 0}, "cluster_size must be a positive integer"),
        ({"cluster_size": 2.5}, "cluster_size must be a positive integer"),
    ],
)
def test_invalid_input_raises(override, message):
    with pytest.raises(ValueError, match=message):
        simulate_binary_experiment(**{**BASE, **override}, seed=0)


def test_total_not_divisible_by_cluster_size_raises():
    with pytest.raises(ValueError, match="divisible"):
        simulate_binary_experiment(**BASE, cluster_size=3, seed=0)


# --- Simulation checks against the z-test and power calculator ---------------


def test_aa_false_positive_rate_within_2_mcse():
    # N = 10,000, alpha = 0.05 -> MCSE = sqrt(0.05 * 0.95 / 10_000) = 0.002179.
    # 5% +/- 2 MCSE = [0.045641, 0.054359] (457 to 543 rejections).
    # A correct 5% test lands inside the band about 95% of the time.
    # Seed fixed once prior to running; deterministic regression guard. If it ever
    # fails, do not re-seed until it passes: run ~20 other seeds in a throwaway
    # script. About 19 in the band means the simulator is fine and this seed was
    # the unlucky 4.6%; many outside means a real bug.
    n_sims = 10_000
    alpha = 0.05
    mcse = math.sqrt(alpha * (1 - alpha) / n_sims)
    rng = np.random.default_rng(42)

    rejections = 0
    for _ in range(n_sims):
        exp = simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.0,
            n_per_arm=1_000,
            seed=rng,
        )
        res = two_proportion_ztest(**dataclasses.asdict(exp), alpha=alpha)
        rejections += res.p_value < alpha

    rejection_rate = rejections / n_sims
    assert rejection_rate == pytest.approx(alpha, abs=2 * mcse, rel=0)


def test_power_matches_sample_size_calculator():
    # Stretch: Day 9 gives n = 3841 per arm for p0 = 0.10, +20% relative lift,
    # alpha = 0.05, power = 0.80. Arm sizes are random with mean 3841, which
    # changes power very little at this size.
    # N = 10,000, power = 0.80 -> MCSE = sqrt(0.80 * 0.20 / 10_000) = 0.004.
    # 0.80 +/- 2 MCSE = [0.792, 0.808]; a random seed lands inside about 95.4% of
    # the time. Seed fixed once prior to running; same re-seeding rule as above.
    n_sims = 10_000
    alpha = 0.05
    target_power = 0.80
    n_arm = sample_size_two_proportions(
        baseline_rate=0.10,
        relative_mde=0.20,
        alpha=alpha,
        power=target_power,
    )
    assert n_arm == 3841

    mcse = math.sqrt(target_power * (1 - target_power) / n_sims)
    rng = np.random.default_rng(42)

    rejections = 0
    for _ in range(n_sims):
        exp = simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.20,
            n_per_arm=n_arm,
            seed=rng,
        )
        res = two_proportion_ztest(**dataclasses.asdict(exp), alpha=alpha)
        rejections += res.p_value < alpha

    rejection_rate = rejections / n_sims
    assert rejection_rate == pytest.approx(target_power, abs=2 * mcse, rel=0)
