import math

import numpy as np
import pytest
from scipy import stats

from experimentguard.means import welch_ttest

TOL = 1e-10


def test_matches_scipy():
    # If I had implemented Student's t by mistake (still returning method="welch"),
    #   these assertions would catch it: statistic, df, p_value, ci_lower, ci_upper
    #   these would still pass: method, difference

    # 1. seeded rng
    rng = np.random.default_rng(42)

    # 2. control:   n=900, mean 50, sd 10
    #    treatment: n=100, mean 53, sd 30
    control = rng.normal(loc=50, scale=10, size=900)
    treatment = rng.normal(loc=53, scale=30, size=100)

    # 3. ref = SciPy's Welch test
    # SciPy computes mean(a) - mean(b), so treatment goes first to match
    # the project's treatment - control convention.
    ref = stats.ttest_ind(treatment, control, equal_var=False)
    ci_ref = ref.confidence_interval(confidence_level=0.95)

    # 4. result = welch_ttest(control, treatment)
    result = welch_ttest(control, treatment)

    # 5. assert: method, difference, statistic, df, p_value, ci_lower, ci_upper
    assert result.method == "welch"
    assert result.difference == pytest.approx(
        treatment.mean() - control.mean(), abs=TOL, rel=0
    )
    assert result.statistic == pytest.approx(ref.statistic, abs=TOL, rel=0)
    assert result.df == pytest.approx(ref.df, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(ref.pvalue, abs=TOL, rel=0)
    assert result.ci_lower == pytest.approx(ci_ref.low, abs=TOL, rel=0)
    assert result.ci_upper == pytest.approx(ci_ref.high, abs=TOL, rel=0)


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

    ref = stats.ttest_ind(treatment, control, equal_var=False)
    ci_ref = ref.confidence_interval(confidence_level=0.95)
    result = welch_ttest(control, treatment)

    assert math.isfinite(result.statistic)
    assert result.statistic == pytest.approx(ref.statistic, abs=TOL, rel=0)
    assert result.df == pytest.approx(ref.df, abs=TOL, rel=0)
    assert result.p_value == pytest.approx(ref.pvalue, rel=1e-9)
    assert result.ci_lower == pytest.approx(ci_ref.low, abs=TOL, rel=0)
    assert result.ci_upper == pytest.approx(ci_ref.high, abs=TOL, rel=0)
