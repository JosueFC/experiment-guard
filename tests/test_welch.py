import math

import numpy as np
import pytest
from scipy import stats

from experimentguard.means import welch_ttest
from experimentguard.results import ComparisonResult

TOL = 1e-10


def assert_matches_scipy(
    control: np.ndarray,
    treatment: np.ndarray,
    *,
    alpha: float = 0.05,
    p_abs: float = TOL,
    p_rel: float = 0,
) -> ComparisonResult:
    # SciPy computes mean(a) - mean(b), so treatment goes first to match
    # the project's treatment - control convention.
    ref = stats.ttest_ind(treatment, control, equal_var=False)
    ci_ref = ref.confidence_interval(confidence_level=1 - alpha)
    result = welch_ttest(control, treatment, alpha=alpha)

    assert result.method == "welch"
    assert result.difference == pytest.approx(
        treatment.mean() - control.mean(), abs=TOL, rel=0
    )
    assert result.statistic == pytest.approx(ref.statistic, abs=TOL, rel=0)
    assert result.df == pytest.approx(ref.df, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(ref.pvalue, abs=p_abs, rel=p_rel)
    assert result.ci_lower == pytest.approx(ci_ref.low, abs=TOL, rel=0)
    assert result.ci_upper == pytest.approx(ci_ref.high, abs=TOL, rel=0)
    return result


def test_matches_scipy():
    # If I had implemented Student's t by mistake (still returning method="welch"),
    #   these assertions would catch it: statistic, df, p_value, ci_lower, ci_upper
    #   these would still pass: method, difference
    rng = np.random.default_rng(42)
    control = rng.normal(loc=50, scale=10, size=900)
    treatment = rng.normal(loc=53, scale=30, size=100)

    assert_matches_scipy(control, treatment)


def test_constant_samples_give_nan():
    control = np.full(100, 19.99)
    treatment = np.full(100, 29.99)

    result = welch_ttest(control, treatment)

    assert math.isnan(result.statistic)
    assert math.isnan(result.df)
    assert math.isnan(result.p_value)
    assert result.difference == pytest.approx(10, abs=TOL, rel=0)


@pytest.mark.filterwarnings("ignore:Precision loss occurred:RuntimeWarning")
def test_one_constant_sample_matches_scipy():
    rng = np.random.default_rng(42)
    control = np.full(50, 19.99)
    treatment = rng.normal(25, 5, 80)

    result = assert_matches_scipy(control, treatment, p_rel=1e-9, p_abs=0)
    assert math.isfinite(result.statistic)


@pytest.mark.parametrize("alpha", [0.05, 0.01])
def test_tiny_sample_matches_scipy(alpha):
    # With n=5 and n=8, df is small (~8-9 for equal variances), so using the
    # normal instead of the t quantile would make the interval far too narrow.
    rng = np.random.default_rng(7)
    control = rng.normal(loc=10, scale=2, size=5)
    treatment = rng.normal(loc=12, scale=2, size=8)

    result = assert_matches_scipy(control, treatment, alpha=alpha)

    # Direct check of the intent, independent of SciPy: the interval must be
    # wider than a normal-quantile interval with the same standard error.
    se = abs(result.difference / result.statistic)
    half_width = (result.ci_upper - result.ci_lower) / 2
    assert half_width > stats.norm.ppf(1 - alpha / 2) * se


def test_swapping_arms_flips_signs_and_swaps_ci():
    # Unequal n and sd ensure asymmetric bugs in SE or df get caught.
    rng = np.random.default_rng(123)
    control = rng.normal(loc=50, scale=10, size=30)
    treatment = rng.normal(loc=55, scale=18, size=50)

    ab = welch_ttest(control, treatment)
    ba = welch_ttest(treatment, control)

    assert ba.method == ab.method
    assert ba.difference == pytest.approx(-ab.difference, abs=TOL, rel=0)
    assert ba.statistic == pytest.approx(-ab.statistic, abs=TOL, rel=0)
    assert ba.df == pytest.approx(ab.df, abs=TOL, rel=0)
    assert ba.p_value == pytest.approx(ab.p_value, abs=TOL, rel=0)
    assert ba.ci_lower == pytest.approx(-ab.ci_upper, abs=TOL, rel=0)
    assert ba.ci_upper == pytest.approx(-ab.ci_lower, abs=TOL, rel=0)


def test_records_alpha_pooled_and_se():
    result = welch_ttest([1.0, 2.0, 3.0], [2.0, 3.0, 5.0], alpha=0.01)

    assert result.alpha == 0.01
    assert result.pooled is False
    assert result.statistic == pytest.approx(
        result.difference / result.se, abs=TOL, rel=0
    )


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("arm", ["control", "treatment"])
def test_non_finite_values_raise(arm, bad):
    samples = {"control": [1.0, 2.0, 3.0], "treatment": [2.0, 3.0, 5.0]}
    samples[arm][1] = bad
    with pytest.raises(ValueError, match=rf"{arm} must contain only finite values"):
        welch_ttest(**samples)


@pytest.mark.parametrize("arm", ["control", "treatment"])
def test_2d_sample_raises(arm):
    samples = {"control": [1.0, 2.0, 3.0], "treatment": [2.0, 3.0, 5.0]}
    samples[arm] = [[1.0, 2.0], [3.0, 4.0]]
    with pytest.raises(ValueError, match=rf"{arm} must be 1-dimensional"):
        welch_ttest(**samples)


@pytest.mark.parametrize("alpha", [0, 1, 1.5])
def test_alpha_outside_unit_interval_raises(alpha):
    with pytest.raises(ValueError, match=r"alpha must be between 0 and 1"):
        welch_ttest(
            control=[1.0, 2.0, 3.0],
            treatment=[2.0, 3.0, 5.0],
            alpha=alpha,
        )


@pytest.mark.parametrize("arm", ["control", "treatment"])
def test_single_observation_sample_raises(arm):
    samples = {"control": [1.0, 2.0, 3.0], "treatment": [2.0, 3.0, 5.0]}
    samples[arm] = [1.0]
    with pytest.raises(
        ValueError, match=rf"{arm} must contain at least 2 observations"
    ):
        welch_ttest(**samples)
