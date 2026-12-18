"""Tests for two-proportion sample size calculations."""

import math
import re

import pytest
from scipy.stats import norm
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize

from experimentguard.power import _sample_size_exact, sample_size_two_proportions

# Contract for src/experimentguard/power.py:
#   _sample_size_exact(p1: float, p2: float, alpha: float, power: float) -> float
#       Unrounded per-group n for a two-sided two-proportion z-test, using the
#       pooled variance 2 * pbar * (1 - pbar) for the critical-value term and the
#       unpooled variance p1 * (1 - p1) + p2 * (1 - p2) for the power term.
#       Raises ValueError (message contains "too small") if p1 == p2.
#
#   sample_size_two_proportions(
#       *,
#       baseline_rate: float,
#       relative_mde: float,
#       alpha: float = 0.05,
#       power: float = 0.80,
#   ) -> int
#       Keyword-only. Returns math.ceil(_sample_size_exact(baseline_rate,
#       baseline_rate * (1 + relative_mde), alpha, power)) as a plain int.
#
#   Error messages (matched as regular expressions below):
#       "baseline_rate must be between 0 and 1"
#       "relative_mde must be positive"    (also for inf: "... positive and finite")
#       "baseline_rate * (1 + relative_mde) must be less than 1"
#       "alpha must be between 0 and 1", "power must be between 0 and 1"
#       "relative_mde is too small ..."    (target rate equals baseline in floats)

BASE = {
    "baseline_rate": 0.10,
    "relative_mde": 0.20,
    "alpha": 0.05,
    "power": 0.80,
}

TARGET_BELOW_ONE = re.escape("baseline_rate * (1 + relative_mde) must be less than 1")


def _reference_exact_n(p1: float, p2: float, alpha: float, power: float) -> float:
    # Written out from the derivation, separately from power.py. It is only used
    # for the rounding test; the statsmodels test is the independent check.
    z_a = float(norm.ppf(1 - alpha / 2))
    z_b = float(norm.ppf(power))
    p_bar = (p1 + p2) / 2
    num = z_a * math.sqrt(2 * p_bar * (1 - p_bar)) + z_b * math.sqrt(
        p1 * (1 - p1) + p2 * (1 - p2)
    )
    return (num / abs(p2 - p1)) ** 2


def _statsmodels_n(p1: float, p2: float) -> float:
    return NormalIndPower().solve_power(
        effect_size=proportion_effectsize(p2, p1),
        alpha=0.05,
        power=0.80,
        ratio=1.0,
        alternative="two-sided",
    )


def test_reference_case_returns_3841_as_int():
    # 10% baseline with 20% relative lift -> p2 = 0.12 (exact = 3840.847...).
    n = sample_size_two_proportions(**BASE)

    assert type(n) is int
    assert n == 3841


@pytest.mark.parametrize(
    ("baseline_rate", "relative_mde"),
    [
        (0.50, 0.20),  # exact = 387.338... -> 388
        (0.20, 0.10),  # exact = 6509.466... -> 6510
    ],
)
def test_always_rounds_up(baseline_rate, relative_mde):
    p2 = baseline_rate * (1 + relative_mde)
    exact = _reference_exact_n(baseline_rate, p2, alpha=0.05, power=0.80)
    n = sample_size_two_proportions(
        baseline_rate=baseline_rate,
        relative_mde=relative_mde,
        alpha=0.05,
        power=0.80,
    )

    assert type(n) is int
    assert n >= exact
    assert n - 1 < exact


def test_monotonicity_in_power_alpha_and_mde():
    base_n = sample_size_two_proportions(**BASE)

    assert sample_size_two_proportions(**{**BASE, "power": 0.90}) > base_n
    assert sample_size_two_proportions(**{**BASE, "alpha": 0.01}) > base_n
    assert sample_size_two_proportions(**{**BASE, "relative_mde": 0.10}) > base_n


def test_symmetry_when_swapping_rates():
    # Direct swap (p1, p2) <-> (p2, p1) uses the internal helper because the
    # public API requires relative_mde > 0. Compared with a tight relative
    # tolerance, not ==, so the test does not depend on float addition order.
    for p1, p2 in [(0.10, 0.12), (0.05, 0.25)]:
        forward = _sample_size_exact(p1, p2, alpha=0.05, power=0.80)
        backward = _sample_size_exact(p2, p1, alpha=0.05, power=0.80)
        assert forward == pytest.approx(backward, rel=1e-12, abs=0)

    # Complementary pair (0.10, 0.12) vs (0.88, 0.90) keeps relative_mde > 0.
    low = sample_size_two_proportions(baseline_rate=0.10, relative_mde=0.20)
    high = sample_size_two_proportions(baseline_rate=0.88, relative_mde=0.02 / 0.88)
    assert low == high


@pytest.mark.parametrize("baseline_rate", [0.01, 0.05, 0.10, 0.30, 0.50])
def test_agrees_with_statsmodels_within_measured_tolerance(baseline_rate):
    # Valid only in this regime: 20% relative MDE, baselines 1%-50%, alpha=0.05,
    # power=0.80. The largest measured gap vs. statsmodels NormalIndPower
    # (Cohen's h) is ~0.20% at p1=0.01 (ceiled: 42693 vs 42607); rel=0.005 gives
    # ~2.5x headroom. Larger jumps diverge much more (next test).
    rel_mde = 0.20
    p2 = baseline_rate * (1 + rel_mde)
    n = sample_size_two_proportions(
        baseline_rate=baseline_rate, relative_mde=rel_mde, alpha=0.05, power=0.80
    )

    assert n == pytest.approx(_statsmodels_n(baseline_rate, p2), rel=0.005, abs=0)


def test_large_relative_jump_diverges_from_statsmodels():
    # Documents where the two approximations stop agreeing: 1% -> 5% (a 400%
    # relative jump) measured ~13.8% apart, with this formula the larger one.
    # If this ever fails, the "within 0.5%" test above no longer describes the
    # whole formula, only the regime it was measured in.
    n = sample_size_two_proportions(baseline_rate=0.01, relative_mde=4.0)
    sm_n = _statsmodels_n(0.01, 0.05)

    assert n > sm_n
    assert n / sm_n - 1 > 0.05


def test_arguments_are_keyword_only():
    with pytest.raises(TypeError):
        sample_size_two_proportions(0.10, 0.20)  # type: ignore[misc]


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"baseline_rate": 0.0}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": 1.0}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": -0.1}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": 1.2}, "baseline_rate must be between 0 and 1"),
        ({"baseline_rate": math.nan}, "baseline_rate must be between 0 and 1"),
        ({"relative_mde": 0.0}, "relative_mde must be positive"),
        ({"relative_mde": -0.2}, "relative_mde must be positive"),
        ({"relative_mde": math.nan}, "relative_mde must be positive"),
        ({"relative_mde": math.inf}, "relative_mde must be positive"),
        ({"baseline_rate": 0.9, "relative_mde": 0.2}, TARGET_BELOW_ONE),
        ({"baseline_rate": 0.8, "relative_mde": 0.25}, TARGET_BELOW_ONE),
        ({"baseline_rate": 0.5, "relative_mde": 1.0}, TARGET_BELOW_ONE),
        # 0.10 * (1 + 1e-20) == 0.10 in floating point: no effect to detect.
        ({"relative_mde": 1e-20}, "relative_mde is too small"),
        ({"alpha": 0.0}, "alpha must be between 0 and 1"),
        ({"alpha": 1.0}, "alpha must be between 0 and 1"),
        ({"alpha": -0.05}, "alpha must be between 0 and 1"),
        ({"alpha": 1.5}, "alpha must be between 0 and 1"),
        ({"alpha": math.nan}, "alpha must be between 0 and 1"),
        ({"power": 0.0}, "power must be between 0 and 1"),
        ({"power": 1.0}, "power must be between 0 and 1"),
        ({"power": -0.1}, "power must be between 0 and 1"),
        ({"power": 1.2}, "power must be between 0 and 1"),
        ({"power": math.nan}, "power must be between 0 and 1"),
    ],
)
def test_invalid_input_raises(override, message):
    with pytest.raises(ValueError, match=message):
        sample_size_two_proportions(**{**BASE, **override})
