"""Tests for the k-arm Sample Ratio Mismatch (SRM) chi-square test."""

import dataclasses
import math

import numpy as np
import pytest
from scipy import stats

from experimentguard.srm import SRMResult, srm_check

TOL = 1e-10
REL = 1e-9


# --- Hand-calculated cases ---------------------------------------------------


@pytest.mark.parametrize(
    ("counts", "expected", "stat_ref", "df_ref", "p_ref", "flagged_ref"),
    [
        pytest.param([5_000, 5_000], None, 0.0, 1, 1.0, False, id="equal-2arm-exact"),
        pytest.param(
            [5_200, 4_800],
            None,
            16.0,
            1,
            math.erfc(math.sqrt(8)),
            True,
            id="equal-2arm-flagged",
        ),
        pytest.param(
            [5_100, 4_900],
            None,
            4.0,
            1,
            math.erfc(math.sqrt(2)),
            False,
            id="equal-2arm-unflagged-at-0001",
        ),
        pytest.param(
            [1_100, 1_000, 900],
            None,
            20.0,
            2,
            math.exp(-10),
            True,
            id="equal-3arm-flagged",
        ),
        pytest.param(
            [9_000, 1_000],
            [0.9, 0.1],
            0.0,
            1,
            1.0,
            False,
            id="unequal-2arm-exact",
        ),
    ],
)
def test_hand_calculated_cases(counts, expected, stat_ref, df_ref, p_ref, flagged_ref):
    # Closed-form survival functions keep references independent of SciPy:
    #   df = 1: P(chi2 >= x) = erfc(sqrt(x / 2))
    #   df = 2: P(chi2 >= x) = exp(-x / 2)
    result = srm_check(counts, expected)

    assert result.statistic == pytest.approx(stat_ref, abs=TOL, rel=0)
    assert result.df == df_ref
    if p_ref == 1.0:
        assert result.p_value == pytest.approx(1.0, abs=TOL, rel=0)
    else:
        assert result.p_value == pytest.approx(p_ref, rel=REL, abs=0)
    assert result.alpha == 0.001
    assert result.flagged is flagged_ref


# --- Cross-check with SciPy and precision checks -----------------------------


@pytest.mark.parametrize(
    ("counts", "expected"),
    [
        pytest.param([4_850, 5_150], None, id="two-arm-equal"),
        pytest.param([2_400, 2_550, 2_510, 2_540], None, id="four-arm-equal"),
        pytest.param([6_900, 2_050, 1_050], [0.7, 0.2, 0.1], id="three-arm-weighted"),
        pytest.param([1_200, 800, 500, 500], [0.4, 0.3, 0.15, 0.15], id="four-arm-wt"),
    ],
)
def test_matches_scipy_chisquare(counts, expected):
    n = sum(counts)
    k = len(counts)
    f_exp = [n / k] * k if expected is None else [n * share for share in expected]
    ref = stats.chisquare(counts, f_exp=f_exp)

    result = srm_check(counts, expected)

    assert result.statistic == pytest.approx(ref.statistic, abs=TOL, rel=0)
    assert result.df == k - 1
    assert result.p_value == pytest.approx(ref.pvalue, rel=REL, abs=0)
    assert result.flagged is bool(ref.pvalue < 0.001)


def test_far_tail_p_value_keeps_relative_precision():
    # 6,000 vs 4,000 (E = 5,000 each): chi2 = 2 * 1,000^2 / 5,000 = 400, df = 1.
    # P(chi2 >= 400) = erfc(sqrt(200)) = 5.507248237e-89.
    # 1 - chi2.cdf(400, 1) rounds to 0.0 in float64 and fails rel=1e-9, abs=0.
    expected_p = math.erfc(math.sqrt(200))

    result = srm_check([6_000, 4_000])

    assert result.statistic == pytest.approx(400.0, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(expected_p, rel=REL, abs=0)
    assert result.flagged is True


def test_zero_count_in_one_arm_is_valid():
    # Total is positive (100), so an empty arm is an extreme SRM, not an error.
    # E = [50, 50], chi2 = 2 * 50^2 / 50 = 100, df = 1, p = erfc(sqrt(50)).
    result = srm_check([0, 100])

    assert result.statistic == pytest.approx(100.0, abs=TOL, rel=0)
    assert result.df == 1
    assert result.p_value == pytest.approx(math.erfc(math.sqrt(50)), rel=REL, abs=0)
    assert result.flagged is True


def test_expected_shares_allow_floating_point_rounding():
    # In float64, sum([0.3, 0.6, 0.1]) is 0.9999999999999999, not exactly 1.0.
    result = srm_check([300, 600, 100], [0.3, 0.6, 0.1])

    assert result.statistic == pytest.approx(0.0, abs=TOL, rel=0)
    assert result.df == 2
    assert result.p_value == pytest.approx(1.0, abs=TOL, rel=0)
    assert result.flagged is False


def test_alpha_controls_flagged():
    # For 5,100 vs 4,900, chi2 = 4 and p = erfc(sqrt(2)) = 0.045500...
    strict = srm_check([5_100, 4_900], alpha=0.001)
    loose = srm_check([5_100, 4_900], alpha=0.05)

    assert strict.alpha == 0.001
    assert strict.flagged is False
    assert loose.alpha == 0.05
    assert loose.flagged is True


# --- Result object and API ---------------------------------------------------


def test_result_is_frozen_dataclass_with_plain_types():
    result = srm_check([5_200, 4_800])

    assert isinstance(result, SRMResult)
    assert dataclasses.is_dataclass(result)
    assert type(result.statistic) is float
    assert type(result.df) is int
    assert type(result.p_value) is float
    assert type(result.alpha) is float
    assert type(result.flagged) is bool
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.flagged = False


def test_accepts_numpy_integers_and_arrays():
    from_list = srm_check([np.int64(5_200), np.int64(4_800)])
    from_array = srm_check(np.array([5_200, 4_800]))

    assert from_list.statistic == pytest.approx(16.0, abs=TOL, rel=0)
    assert from_array == from_list


def test_alpha_is_keyword_only():
    with pytest.raises(TypeError):
        srm_check([5_000, 5_000], None, 0.05)


# --- Invalid input -----------------------------------------------------------


@pytest.mark.parametrize("counts", [[], [100]])
def test_fewer_than_two_arms_raises(counts):
    with pytest.raises(ValueError):
        srm_check(counts)


@pytest.mark.parametrize("counts", [[-1, 100], [100, -1], [50, -5, 50]])
def test_negative_count_raises(counts):
    with pytest.raises(ValueError):
        srm_check(counts)


@pytest.mark.parametrize("bad", [50.5, 50.0, "50", True, False, None])
def test_non_integer_count_raises(bad):
    with pytest.raises(ValueError):
        srm_check([50, bad])


@pytest.mark.parametrize("counts", [[0, 0], [0, 0, 0]])
def test_zero_total_raises(counts):
    with pytest.raises(ValueError):
        srm_check(counts)


@pytest.mark.parametrize(
    ("counts", "expected"),
    [
        ([100, 100], [1.0]),
        ([100, 100], [0.4, 0.3, 0.3]),
        ([100, 100, 100], [0.5, 0.5]),
    ],
)
def test_wrong_length_expected_raises(counts, expected):
    with pytest.raises(ValueError):
        srm_check(counts, expected)


@pytest.mark.parametrize(
    "expected",
    [
        [0.0, 1.0],
        [1.0, 0.0],
        [-0.1, 1.1],
        [math.nan, 0.5],
        [math.inf, 0.5],
        ["0.5", 0.5],
    ],
)
def test_non_positive_or_non_finite_share_raises(expected):
    with pytest.raises(ValueError):
        srm_check([100, 100], expected)


@pytest.mark.parametrize(
    "expected",
    [
        [0.4, 0.4],
        [0.6, 0.6],
        [0.5, 0.501],
        [0.3, 0.3, 0.3],
    ],
)
def test_expected_shares_not_summing_to_one_raises(expected):
    counts = [100] * len(expected)
    with pytest.raises(ValueError):
        srm_check(counts, expected)


@pytest.mark.parametrize("alpha", [0, 1, -0.05, 1.5, math.nan, math.inf, None, "0.05"])
def test_alpha_outside_unit_interval_raises(alpha):
    with pytest.raises(ValueError):
        srm_check([5_000, 5_000], alpha=alpha)
