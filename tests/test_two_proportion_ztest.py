"""Tests for the two-proportion z-test.

Conventions follow docs/ademp.md: arm 0 is control, arm 1 is treatment, and the
estimand is the absolute difference p1 - p0 (treatment minus control).

By default (``pooled=False``) the z statistic and p-value use the unpooled
(Wald) standard error, matching the returned Wald confidence interval and the
"naive analysis" of the ADEMP plan. ``pooled=True`` gives the classic pooled
test that statsmodels' ``proportions_ztest`` computes. The confidence interval
is always the unpooled Wald interval.
"""

import dataclasses
import math
import re

import numpy as np
import pytest
from scipy.stats import norm

# Imported as a module: a bare `test_proportions_2indep` name would be
# collected by pytest as a test function.
from statsmodels.stats import proportion as sm_prop

from experimentguard import ComparisonResult, two_proportion_ztest

TOL = 1e-10
REL = 1e-9

# (successes_control, total_control, successes_treatment, total_treatment)
REFERENCE_CASES = [
    pytest.param(50, 500, 60, 500, id="equal-n-small-lift"),
    pytest.param(12, 1_000, 25, 1_200, id="unequal-n-low-rate"),
    pytest.param(2_300, 10_000, 2_210, 10_000, id="treatment-worse"),
    pytest.param(5_123, 100_000, 5_321, 100_000, id="large-n"),
]


def run(x0, n0, x1, n1, **kwargs):
    return two_proportion_ztest(
        successes_control=x0,
        total_control=n0,
        successes_treatment=x1,
        total_treatment=n1,
        **kwargs,
    )


# --- Comparison with statsmodels ---------------------------------------------


@pytest.mark.parametrize(("x0", "n0", "x1", "n1"), REFERENCE_CASES)
def test_pooled_matches_statsmodels_proportions_ztest(x0, n0, x1, n1):
    # statsmodels computes count[0]/nobs[0] - count[1]/nobs[1], so treatment
    # goes first to get p1 - p0.
    z_ref, p_ref = sm_prop.proportions_ztest([x1, x0], [n1, n0])
    result = run(x0, n0, x1, n1, pooled=True)
    assert result.statistic == pytest.approx(z_ref, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(p_ref, rel=REL, abs=0)


@pytest.mark.parametrize(("x0", "n0", "x1", "n1"), REFERENCE_CASES)
def test_unpooled_matches_statsmodels_wald_test(x0, n0, x1, n1):
    ref = sm_prop.test_proportions_2indep(x1, n1, x0, n0, method="wald", compare="diff")
    result = run(x0, n0, x1, n1, pooled=False)
    assert result.statistic == pytest.approx(ref.statistic, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(ref.pvalue, rel=REL, abs=0)


@pytest.mark.parametrize("alpha", [0.05, 0.01, 0.10])
@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(("x0", "n0", "x1", "n1"), REFERENCE_CASES)
def test_ci_matches_statsmodels_wald_interval(x0, n0, x1, n1, pooled, alpha):
    low_ref, high_ref = sm_prop.confint_proportions_2indep(
        x1, n1, x0, n0, method="wald", compare="diff", alpha=alpha
    )
    result = run(x0, n0, x1, n1, alpha=alpha, pooled=pooled)
    assert result.ci_lower == pytest.approx(low_ref, abs=TOL, rel=0)
    assert result.ci_upper == pytest.approx(high_ref, abs=TOL, rel=0)


@pytest.mark.parametrize(("x0", "n0", "x1", "n1"), REFERENCE_CASES)
def test_difference_is_treatment_minus_control(x0, n0, x1, n1):
    result = run(x0, n0, x1, n1)
    assert result.difference == pytest.approx(x1 / n1 - x0 / n0, abs=TOL, rel=0)


# --- Hand-calculated cases ---------------------------------------------------

Z_975 = 1.959963984540054  # standard normal 97.5% quantile, for 95% intervals


def test_hand_case_equal_n_unpooled():
    # Control 40/100 = 0.4, treatment 60/100 = 0.6.
    # difference = 0.6 - 0.4 = 0.2
    # SE = sqrt(0.6*0.4/100 + 0.4*0.6/100) = sqrt(0.0024 + 0.0024)
    #    = sqrt(0.0048) = 0.069282032...
    # z = 0.2 / sqrt(0.0048) = 0.2 / (0.04*sqrt(3)) = 5/sqrt(3) = 2.886751346
    # p = 2 * (1 - Phi(2.886751346)) = 0.003892417
    # 95% CI = 0.2 +/- 1.959964 * 0.069282 = 0.2 +/- 0.135790
    #        = (0.064210, 0.335790)
    result = run(40, 100, 60, 100, pooled=False)
    assert result.difference == pytest.approx(0.2, abs=TOL, rel=0)
    assert result.statistic == pytest.approx(5 / math.sqrt(3), abs=TOL, rel=0)
    assert result.p_value == pytest.approx(0.003892417122778628, rel=REL, abs=0)
    half_width = Z_975 * math.sqrt(0.0048)
    assert result.ci_lower == pytest.approx(0.2 - half_width, abs=TOL, rel=0)
    assert result.ci_upper == pytest.approx(0.2 + half_width, abs=TOL, rel=0)
    assert result.ci_lower == pytest.approx(0.064210, abs=1e-6, rel=0)
    assert result.ci_upper == pytest.approx(0.335790, abs=1e-6, rel=0)


def test_hand_case_equal_n_pooled():
    # Same data. Pooled rate = (40 + 60) / (100 + 100) = 0.5
    # SE = sqrt(0.5*0.5*(1/100 + 1/100)) = sqrt(0.25*0.02) = sqrt(0.005)
    #    = 0.070710678...
    # z = 0.2 / sqrt(0.005) = 2*sqrt(2) = 2.828427125
    # p = 2 * (1 - Phi(2.828427125)) = 0.004677735
    # The CI does not change: it is always the unpooled Wald interval.
    result = run(40, 100, 60, 100, pooled=True)
    assert result.statistic == pytest.approx(2 * math.sqrt(2), abs=TOL, rel=0)
    assert result.p_value == pytest.approx(0.0046777349810472576, rel=REL, abs=0)
    half_width = Z_975 * math.sqrt(0.0048)
    assert result.ci_lower == pytest.approx(0.2 - half_width, abs=TOL, rel=0)
    assert result.ci_upper == pytest.approx(0.2 + half_width, abs=TOL, rel=0)


def test_hand_case_unequal_n():
    # Control 10/50 = 0.2, treatment 30/100 = 0.3, difference = 0.1
    # Unpooled SE = sqrt(0.3*0.7/100 + 0.2*0.8/50) = sqrt(0.0021 + 0.0032)
    #             = sqrt(0.0053) = 0.072801099
    #   z = 0.1 / 0.072801099 = 1.373605639
    #   95% CI = 0.1 +/- 1.959964 * 0.072801 = (-0.042688, 0.242688)
    # Pooled rate = 40/150 = 4/15
    # Pooled SE = sqrt(4/15 * 11/15 * (1/50 + 1/100)) = sqrt(44/225 * 3/100)
    #           = sqrt(132/22500) = 0.076594169
    #   z = 0.1 / 0.076594169 = 1.305582420
    unpooled = run(10, 50, 30, 100, pooled=False)
    assert unpooled.difference == pytest.approx(0.1, abs=TOL, rel=0)
    assert unpooled.statistic == pytest.approx(0.1 / math.sqrt(0.0053), abs=TOL, rel=0)
    assert unpooled.ci_lower == pytest.approx(-0.042688, abs=1e-6, rel=0)
    assert unpooled.ci_upper == pytest.approx(0.242688, abs=1e-6, rel=0)

    pooled = run(10, 50, 30, 100, pooled=True)
    assert pooled.statistic == pytest.approx(
        0.1 / math.sqrt(132 / 22500), abs=TOL, rel=0
    )
    assert pooled.p_value == pytest.approx(
        2 * norm.sf(0.1 / math.sqrt(132 / 22500)), rel=REL, abs=0
    )


def test_hand_case_no_difference():
    # Control 30/100 = treatment 30/100 = 0.3, so difference = 0 and z = 0.
    # p = 2 * (1 - Phi(0)) = 2 * 0.5 = 1
    # SE = sqrt(0.3*0.7/100 * 2) = sqrt(0.0042) = 0.064807407
    # 95% CI = 0 +/- 1.959964 * 0.064807 = (-0.127020, 0.127020)
    result = run(30, 100, 30, 100)
    assert result.difference == 0
    assert result.statistic == 0
    assert result.p_value == pytest.approx(1.0, abs=TOL, rel=0)
    assert result.ci_lower == pytest.approx(-0.127020, abs=1e-6, rel=0)
    assert result.ci_upper == pytest.approx(0.127020, abs=1e-6, rel=0)


def test_negative_effect_gives_negative_z():
    # Swapping the arms of the first hand case flips every sign.
    result = run(60, 100, 40, 100, pooled=False)
    assert result.difference == pytest.approx(-0.2, abs=TOL, rel=0)
    assert result.statistic == pytest.approx(-5 / math.sqrt(3), abs=TOL, rel=0)
    assert result.p_value == pytest.approx(0.003892417122778628, rel=REL, abs=0)


@pytest.mark.parametrize("pooled", [False, True])
def test_zero_standard_error_gives_nan_z_and_p(pooled):
    # Both arms 0/100: every SE is 0, so z is undefined. The function returns
    # NaN instead of raising, so one degenerate replication cannot stop a
    # simulation run (docs/ademp.md counts non-finite estimates instead).
    result = run(0, 100, 0, 100, pooled=pooled)
    assert result.difference == 0
    assert math.isnan(result.statistic)
    assert math.isnan(result.p_value)
    assert result.ci_lower == 0
    assert result.ci_upper == 0


def test_zero_vs_hundred_percent_is_undefined_only_when_unpooled():
    # Control 0/100 = 0.0, treatment 100/100 = 1.0, difference = 1.0.
    # Unpooled SE is 0, so z and p are NaN and the Wald CI collapses to [1, 1];
    # under p_value < alpha, NaN evaluates to False (not significant).
    # Pooled rate = (0 + 100) / (100 + 100) = 0.5.
    # Pooled SE = sqrt(0.5*0.5*(1/100 + 1/100)) = sqrt(0.25*0.02) = sqrt(0.005)
    #           = 1 / (10 * sqrt(2)) = 0.070710678...
    # z = 1.0 / (1 / (10 * sqrt(2))) = 10 * sqrt(2) = sqrt(200) = 14.142135624.
    unpooled = run(0, 100, 100, 100, pooled=False)
    assert unpooled.difference == 1
    assert math.isnan(unpooled.statistic)
    assert math.isnan(unpooled.p_value)
    assert unpooled.ci_lower == 1
    assert unpooled.ci_upper == 1

    pooled = run(0, 100, 100, 100, pooled=True)
    assert pooled.statistic == pytest.approx(10 * math.sqrt(2), abs=TOL, rel=0)
    assert pooled.p_value < 0.05


# --- Result object -----------------------------------------------------------


def test_result_is_frozen_dataclass():
    result = run(40, 100, 60, 100)
    assert isinstance(result, ComparisonResult)
    assert dataclasses.is_dataclass(result)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.statistic = 0.0


def test_result_fields_are_plain_floats():
    result = run(40, 100, 60, 100)
    for field in ("difference", "statistic", "p_value", "ci_lower", "ci_upper"):
        assert type(getattr(result, field)) is float, field


def test_accepts_numpy_integers():
    # Simulations draw counts with numpy, so numpy integers must work.
    result = run(np.int64(40), np.int64(100), np.int64(60), np.int64(100))
    assert result.statistic == pytest.approx(0.2 / math.sqrt(0.0048), abs=TOL, rel=0)


def test_arguments_are_keyword_only():
    # Four positional integers are easy to swap silently, so they are refused.
    with pytest.raises(TypeError):
        two_proportion_ztest(40, 100, 60, 100)


# --- Invalid input -----------------------------------------------------------

VALID = {
    "successes_control": 40,
    "total_control": 100,
    "successes_treatment": 60,
    "total_treatment": 100,
}


@pytest.mark.parametrize("name", ["total_control", "total_treatment"])
@pytest.mark.parametrize("bad", [0, -5])
def test_non_positive_total_raises(name, bad):
    # Successes are set to 0 so only the total is invalid.
    kwargs = {**VALID, name: bad, name.replace("total", "successes"): 0}
    with pytest.raises(ValueError, match=rf"{name} must be positive, got {bad}"):
        two_proportion_ztest(**kwargs)


@pytest.mark.parametrize("name", ["successes_control", "successes_treatment"])
def test_negative_successes_raises(name):
    kwargs = {**VALID, name: -1}
    with pytest.raises(ValueError, match=rf"{name} must be non-negative, got -1"):
        two_proportion_ztest(**kwargs)


@pytest.mark.parametrize("arm", ["control", "treatment"])
def test_successes_above_total_raises(arm):
    kwargs = {**VALID, f"successes_{arm}": 101}
    with pytest.raises(
        ValueError,
        match=rf"successes_{arm} \(101\) cannot exceed total_{arm} \(100\)",
    ):
        two_proportion_ztest(**kwargs)


@pytest.mark.parametrize("name", list(VALID))
@pytest.mark.parametrize("bad", [40.5, 40.0, "40", True, None])
def test_non_integer_counts_raise(name, bad):
    kwargs = {**VALID, name: bad}
    with pytest.raises(
        ValueError, match=re.escape(f"{name} must be an integer, got {bad!r}")
    ):
        two_proportion_ztest(**kwargs)


@pytest.mark.parametrize("alpha", [0, 1, -0.05, 1.5, math.nan])
def test_alpha_outside_unit_interval_raises(alpha):
    with pytest.raises(ValueError, match=r"alpha must be between 0 and 1"):
        two_proportion_ztest(**VALID, alpha=alpha)


@pytest.mark.parametrize(
    ("x_control", "n_control", "x_treatment", "n_treatment"),
    [
        pytest.param(40, 1_000, 59, 1_000, id="equal-arms-positive"),
        pytest.param(59, 1_000, 40, 1_000, id="equal-arms-negative"),
        pytest.param(126, 3_000, 20, 300, id="unequal-arms-positive"),
        pytest.param(20, 300, 126, 3_000, id="unequal-arms-negative"),
    ],
)
def test_default_p_value_and_interval_agree(
    x_control, n_control, x_treatment, n_treatment
):
    result = two_proportion_ztest(
        successes_control=x_control,
        total_control=n_control,
        successes_treatment=x_treatment,
        total_treatment=n_treatment,
    )

    significant = result.p_value < 0.05
    excludes_zero = result.ci_lower > 0 or result.ci_upper < 0

    assert significant == excludes_zero


def test_default_records_alpha_pooled_and_se():
    result = run(40, 100, 60, 100, alpha=0.01)

    assert result.alpha == 0.01
    assert result.pooled is False
    assert result.statistic == pytest.approx(
        result.difference / result.se, abs=TOL, rel=0
    )


def test_se_is_always_unpooled_while_statistics_differ():
    unpooled = run(10, 50, 30, 100, pooled=False)
    pooled = run(10, 50, 30, 100, pooled=True)
    expected_se = math.sqrt(0.0053)

    assert unpooled.se == pytest.approx(expected_se, abs=TOL, rel=0)
    assert pooled.se == pytest.approx(expected_se, abs=TOL, rel=0)
    assert unpooled.statistic != pooled.statistic


def test_far_tail_p_value_keeps_relative_precision():
    # Control 400/4,000 = 0.1, treatment 800/4,000 = 0.2, difference = 0.1.
    # Unpooled variance = 0.1*0.9/4,000 + 0.2*0.8/4,000
    #                   = (0.09 + 0.16) / 4,000 = 0.25 / 4,000 = 1 / 16,000.
    # Unpooled SE = sqrt(1 / 16,000) = 1 / (40 * sqrt(10)) = 0.007905694...
    # z = 0.1 / (1 / (40 * sqrt(10))) = 4 * sqrt(10) = sqrt(160) = 12.649110641.
    # Two-sided normal p-value = erfc(sqrt(160) / sqrt(2)) = erfc(sqrt(80))
    #                          = 1.131483790e-36.
    # 2 * (1 - norm.cdf(z)) rounds norm.cdf(z) to 1.0 and returns 0.0 here,
    # which would still pass abs=1e-10 but fails rel=1e-9, abs=0.
    z_expected = math.sqrt(160)
    expected_p = math.erfc(z_expected / math.sqrt(2))

    result = run(400, 4_000, 800, 4_000)

    assert result.p_value == pytest.approx(expected_p, rel=1e-9, abs=0)
