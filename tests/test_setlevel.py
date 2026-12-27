"""Tests for set-level SRM dispersion and imbalance-count diagnostics."""

import math

import numpy as np
import pytest
from scipy.stats import chi2

from experimentguard.setlevel import (
    eligible_tests,
    imbalance_count_check,
    pooled_dispersion_check,
)

TOL = 1e-10
REL = 1e-9

# Exact sentence from docs/ademp.md, Amendment 2, change 2.
AMENDMENT_2_MESSAGE = (
    "Counts in this set vary more than independent, equal-probability "
    "assignment allows. Possible causes include clumped assignment, "
    "arm-specific loss and unequal intended shares. Counts alone cannot say "
    "which."
)


# --- Eligibility filtering ---------------------------------------------------


def test_eligible_tests_filters_by_expected_count_not_observed():
    # Equal-share expected counts:
    #   [5, 5]     -> E = 5.0 (kept)
    #   [4, 5]     -> E = 4.5 (excluded)
    #   [4, 6]     -> E = 5.0 (kept)
    #   [2, 2, 11] -> E = 5.0 (kept, even though two observed counts are < 5)
    experiments = [[5, 5], [4, 5], [4, 6], [2, 2, 11]]

    kept, n_excluded = eligible_tests(experiments)

    assert kept == [[5, 5], [4, 6], [2, 2, 11]]
    assert n_excluded == 1


def test_both_checks_reject_ineligible_tests():
    with pytest.raises(ValueError):
        pooled_dispersion_check([[500, 500], [4, 5]])

    with pytest.raises(ValueError):
        imbalance_count_check([[500, 500]] * 19 + [[4, 5]])


# --- Pooled dispersion check -------------------------------------------------


def test_pooled_dispersion_combines_two_and_three_arm_tests():
    # [5200, 4800]: chi2 = 16, df = 1
    # [1100, 1000, 900]: chi2 = 20, df = 2
    # Total X = 36, df = 3, phi = 36 / 3 = 12.
    result = pooled_dispersion_check([[5_200, 4_800], [1_100, 1_000, 900]])

    assert result.statistic == pytest.approx(36.0, abs=TOL, rel=0)
    assert result.df == 3
    assert result.phi == pytest.approx(12.0, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(float(chi2.sf(36.0, df=3)), rel=REL, abs=0)
    assert result.flagged is True
    assert result.message == AMENDMENT_2_MESSAGE


def test_pooled_dispersion_exact_equal_arms_is_unflagged():
    result = pooled_dispersion_check([[500, 500]] * 20)

    assert result.statistic == pytest.approx(0.0, abs=TOL, rel=0)
    assert result.df == 20
    assert result.phi == pytest.approx(0.0, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(1.0, abs=TOL, rel=0)
    assert result.flagged is False
    assert result.message is None


def test_pooled_dispersion_rejects_empty_input():
    with pytest.raises(ValueError):
        pooled_dispersion_check([])


# --- Imbalance count check ---------------------------------------------------


def test_imbalance_count_flags_sixteen_of_twenty():
    # [520, 480]: chi2 = 1.6, p = 0.2059 < 0.5 (imbalanced).
    # [500, 500]: chi2 = 0.0, p = 1.0 >= 0.5 (balanced).
    # P(Binomial(20, 0.5) >= 16) = sum(C(20, k), k=16..20) / 2^20 = 0.005909...
    expected_p = sum(math.comb(20, k) for k in range(16, 21)) / (2**20)
    experiments = [[520, 480]] * 16 + [[500, 500]] * 4

    result = imbalance_count_check(experiments)

    assert result.n_imbalanced == 16
    assert result.p_value == pytest.approx(expected_p, rel=REL, abs=0)
    assert result.flagged is True
    assert result.message == AMENDMENT_2_MESSAGE


def test_imbalance_count_does_not_flag_fifteen_of_twenty():
    # P(Binomial(20, 0.5) >= 15) = sum(C(20, k), k=15..20) / 2^20 = 0.020695...
    expected_p = sum(math.comb(20, k) for k in range(15, 21)) / (2**20)
    experiments = [[520, 480]] * 15 + [[500, 500]] * 5

    result = imbalance_count_check(experiments)

    assert result.n_imbalanced == 15
    assert result.p_value == pytest.approx(expected_p, rel=REL, abs=0)
    assert result.flagged is False
    assert result.message is None


@pytest.mark.parametrize("n_tests", [19, 21])
def test_imbalance_count_requires_exact_twenty_tests(n_tests):
    with pytest.raises(ValueError):
        imbalance_count_check([[500, 500]] * n_tests)


# --- Disagreement between the two checks -------------------------------------


def test_single_extreme_imbalance_flags_pooled_only():
    # [700, 300]: chi2 = (200^2 / 500) * 2 = 160; df = 20; phi = 160 / 20 = 8.
    # Only 1 of 20 tests is imbalanced, so the count check stays quiet.
    experiments = [[500, 500]] * 19 + [[700, 300]]

    pooled = pooled_dispersion_check(experiments)
    counted = imbalance_count_check(experiments)

    assert pooled.statistic == pytest.approx(160.0, abs=TOL, rel=0)
    assert pooled.df == 20
    assert pooled.phi == pytest.approx(8.0, abs=TOL, rel=0)
    assert pooled.flagged is True
    assert pooled.message == AMENDMENT_2_MESSAGE

    assert counted.n_imbalanced == 1
    assert counted.flagged is False
    assert counted.message is None


# --- Simulation checks -------------------------------------------------------


def _simulate_sets(
    n_sets: int, *, cluster_size: int, seed: int
) -> list[list[list[int]]]:
    rng = np.random.default_rng(seed)
    step_min = math.ceil(1_000 / cluster_size)
    step_max = 5_000 // cluster_size
    sets: list[list[list[int]]] = []
    for _ in range(n_sets):
        # Varying totals in [1,000, 5,000] avoids fixed-N discreteness.
        totals = rng.integers(step_min, step_max + 1, size=20) * cluster_size
        n_trt = rng.binomial(totals // cluster_size, 0.5) * cluster_size
        n_ctrl = totals - n_trt
        sets.append([[int(c), int(t)] for c, t in zip(n_ctrl, n_trt, strict=True)])
    return sets


def test_simulation_null_rates_within_bounds():
    n_sets = 2_000
    sets = _simulate_sets(n_sets, cluster_size=1, seed=42)

    pooled_rate = sum(pooled_dispersion_check(s).flagged for s in sets) / n_sets
    count_rate = sum(imbalance_count_check(s).flagged for s in sets) / n_sets

    assert 0.002 <= pooled_rate <= 0.019
    assert count_rate <= 0.013


def test_simulation_clumps_of_ten_detection_rates():
    n_sets = 2_000
    sets = _simulate_sets(n_sets, cluster_size=10, seed=42)

    pooled_rate = sum(pooled_dispersion_check(s).flagged for s in sets) / n_sets
    count_rate = sum(imbalance_count_check(s).flagged for s in sets) / n_sets

    assert pooled_rate > 0.95
    assert count_rate > 0.3


def test_pooled_dispersion_default_threshold_is_one_percent():
    # For (500 + d, 500 - d), X = d^2 / 250 on 1 df. The 1% point of a
    # chi-square on 20 df is 37.566, so sums of 37.40 and 37.60 sit on either side.
    below = [22] * 13 + [21, 21, 20, 20, 20, 20, 24]
    above = [22] * 13 + [21, 21, 20, 20, 20, 20, 25]

    def check(deviations):
        return pooled_dispersion_check([(500 + d, 500 - d) for d in deviations])

    assert check(below).p_value == pytest.approx(0.0105, abs=5e-5)
    assert check(above).p_value == pytest.approx(0.0099, abs=5e-5)
    assert not check(below).flagged
    assert check(above).flagged
