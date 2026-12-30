"""Tests for absolute and relative lift intervals (delta method and Katz)."""

import math

import numpy as np
import pytest

from experimentguard.proportions import two_proportion_ztest
from experimentguard.uplift import LiftResult, proportion_lift

# Contract for src/experimentguard/uplift.py:
#   proportion_lift(
#       *, successes_control, total_control,
#       successes_treatment, total_treatment,
#       alpha=0.05, method="katz",  # Literal["katz", "delta"]
#   ) -> LiftResult
#
#   LiftResult fields:
#       method, absolute_lift, abs_ci_lower, abs_ci_upper,
#       relative_lift, relative_se, rel_ci_lower, rel_ci_upper
#   relative_se is the delta-method SE of the relative lift (equivalently of
#   R = p1 / p0), for BOTH methods. The Katz interval is built on the log
#   scale internally, but that SE is not exposed, so the field means the
#   same thing whichever method is chosen.

TOL = 1e-10
Z_975 = 1.959963984540054


def lift(x0, n0, x1, n1, **kwargs):
    return proportion_lift(
        successes_control=x0,
        total_control=n0,
        successes_treatment=x1,
        total_treatment=n1,
        **kwargs,
    )


def _bootstrap_relative_lift(
    x0: int, n0: int, x1: int, n1: int, *, n_boot: int, seed: int
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    p0_b = rng.binomial(n0, x0 / n0, size=n_boot) / n0
    p1_b = rng.binomial(n1, x1 / n1, size=n_boot) / n1
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(p0_b == 0, np.inf, p1_b / p0_b)
    return ratio - 1.0


def _coverage(method, p0, p1, n, *, reps, seed):
    """Coverage of the relative-lift interval, over all replications.

    Replications with x0 = 0 or x1 = 0 give a NaN interval, which counts as not
    covering the true lift (docs/ademp.md, Amendment 1).

    Returns (coverage, share of defined intervals with a lower bound below -1,
    number of defined intervals).
    """
    rng = np.random.default_rng(seed)
    x0s = rng.binomial(n, p0, size=reps)
    x1s = rng.binomial(n, p1, size=reps)
    true_lift = p1 / p0 - 1
    defined = covered = below_minus_one = 0
    for x0, x1 in zip(x0s, x1s, strict=True):
        res = lift(int(x0), n, int(x1), n, method=method)
        if math.isnan(res.rel_ci_lower):
            continue
        defined += 1
        covered += res.rel_ci_lower <= true_lift <= res.rel_ci_upper
        below_minus_one += res.rel_ci_lower < -1
    return covered / reps, below_minus_one / defined, defined


# --- Hand-calculated case ----------------------------------------------------


@pytest.mark.parametrize("method", ["katz", "delta"])
def test_hand_case_relative_lift_and_se(method):
    # Control 40/100 = 0.4, treatment 60/100 = 0.6.
    # R = 1.5, relative_lift = 0.5
    # (1 - p1)/(n1*p1) + (1 - p0)/(n0*p0) = 0.4/60 + 0.6/40 = 13/600
    # SE(log R) = sqrt(13/600), SE(R) = 1.5 * sqrt(13/600) = sqrt(39/800)
    se_log = math.sqrt(13 / 600)
    se_linear = math.sqrt(39 / 800)

    result = lift(40, 100, 60, 100, method=method)

    assert isinstance(result, LiftResult)
    assert result.method == method
    assert result.absolute_lift == pytest.approx(0.2, abs=TOL, rel=0)
    assert result.relative_lift == pytest.approx(0.5, abs=TOL, rel=0)
    assert result.relative_se == pytest.approx(se_linear, abs=TOL, rel=0)

    if method == "delta":
        half_width = Z_975 * se_linear
        expected_low = 0.5 - half_width
        expected_high = 0.5 + half_width
    else:
        log_r, log_hw = math.log(1.5), Z_975 * se_log
        expected_low = math.exp(log_r - log_hw) - 1
        expected_high = math.exp(log_r + log_hw) - 1
    assert result.rel_ci_lower == pytest.approx(expected_low, abs=TOL, rel=0)
    assert result.rel_ci_upper == pytest.approx(expected_high, abs=TOL, rel=0)


# --- Absolute lift -----------------------------------------------------------


@pytest.mark.parametrize("method", ["katz", "delta"])
@pytest.mark.parametrize("alpha", [0.05, 0.01, 0.10])
@pytest.mark.parametrize(
    ("x0", "n0", "x1", "n1"),
    [
        (50, 500, 60, 500),
        (12, 1_000, 25, 1_200),
        (2_300, 10_000, 2_210, 10_000),
    ],
)
def test_absolute_lift_matches_unpooled_ztest(x0, n0, x1, n1, alpha, method):
    z_res = two_proportion_ztest(
        successes_control=x0,
        total_control=n0,
        successes_treatment=x1,
        total_treatment=n1,
        alpha=alpha,
        pooled=False,
    )
    lift_res = lift(x0, n0, x1, n1, alpha=alpha, method=method)
    assert lift_res.absolute_lift == pytest.approx(z_res.difference, abs=TOL, rel=0)
    assert lift_res.abs_ci_lower == pytest.approx(z_res.ci_lower, abs=TOL, rel=0)
    assert lift_res.abs_ci_upper == pytest.approx(z_res.ci_upper, abs=TOL, rel=0)


# --- Agreement with a bootstrap when the ratio is well behaved ---------------


def test_matches_bootstrap_when_well_behaved():
    # p0=0.4, p1=0.6 at n=1000 gives CV(p0) ~ 3.9%, so the ratio is close to
    # normal. With 20_000 draws the tail-quantile Monte Carlo SE is ~0.0013.
    # Katz and linear delta differ from each other by ~0.006 here, so the Katz
    # tolerance must be below that or the test cannot tell the two apart.
    x0, n0, x1, n1 = 400, 1_000, 600, 1_000
    boot = _bootstrap_relative_lift(x0, n0, x1, n1, n_boot=20_000, seed=42)
    boot_low, boot_high = np.quantile(boot, [0.025, 0.975])

    katz = lift(x0, n0, x1, n1, method="katz")
    delta = lift(x0, n0, x1, n1, method="delta")

    assert katz.rel_ci_lower == pytest.approx(boot_low, abs=0.005, rel=0)
    assert katz.rel_ci_upper == pytest.approx(boot_high, abs=0.005, rel=0)
    assert delta.rel_ci_lower == pytest.approx(boot_low, abs=0.015, rel=0)
    assert delta.rel_ci_upper == pytest.approx(boot_high, abs=0.015, rel=0)


# --- Where the delta method breaks down --------------------------------------


def test_small_control_count_gives_impossible_linear_bound():
    # x0 = 5 of 1000: R = 3, SE(log R) = 0.514, so z * SE(log R) ~ 1.0 and the
    # linear lower bound R * (1 - 1.0) - 1 falls below -100%, which a rate
    # cannot do. Katz is built on the log scale, so it cannot.
    delta = lift(5, 1_000, 15, 1_000, method="delta")
    katz = lift(5, 1_000, 15, 1_000, method="katz")

    assert delta.rel_ci_lower < -1.0
    assert katz.rel_ci_lower > 0.0


def test_linear_delta_undercovers_when_control_rate_is_small():
    # True p0 = 0.005, p1 = 0.015, so the true relative lift is 2.0.
    # Measured offline with 200_000 replications: delta covers ~0.92 and its
    # lower bound is below -1 in ~58% of them; Katz covers ~0.96 (conservative).
    reps = 20_000
    d_cov, d_below, _ = _coverage("delta", 0.005, 0.015, 1_000, reps=reps, seed=3)
    k_cov, _, _ = _coverage("katz", 0.005, 0.015, 1_000, reps=reps, seed=3)

    mcse = math.sqrt(0.95 * 0.05 / reps)  # Monte Carlo SE of a coverage rate
    assert d_cov < 0.95 - 5 * mcse
    assert d_below > 0.3
    # Katz: not clearly too narrow, and not so wide that it covers almost always.
    assert 0.95 - 5 * mcse <= k_cov < 0.99
    assert k_cov > d_cov


def test_coverage_counts_missing_intervals_as_misses():
    # With p0 = 0.005, p1 = 0.5 and n = 100, P(x0 >= 1) is only ~0.39, so most
    # replications yield a NaN interval and cannot cover the true lift.
    reps = 2_000
    cov, _, defined = _coverage("katz", 0.005, 0.5, 100, reps=reps, seed=3)

    assert defined < reps / 2
    assert cov <= defined / reps


# --- Degenerate counts -------------------------------------------------------


@pytest.mark.parametrize("method", ["katz", "delta"])
@pytest.mark.parametrize(("x1", "n1"), [(0, 100), (5, 100)])
def test_zero_control_successes_gives_nan_relative_fields(x1, n1, method):
    # The ratio has a zero denominator, but the absolute lift is still defined.
    result = lift(0, 100, x1, n1, method=method)

    assert result.absolute_lift == pytest.approx(x1 / n1, abs=TOL, rel=0)
    assert math.isfinite(result.abs_ci_lower)
    assert math.isfinite(result.abs_ci_upper)
    for field in ("relative_lift", "relative_se", "rel_ci_lower", "rel_ci_upper"):
        assert math.isnan(getattr(result, field)), field


@pytest.mark.parametrize("method", ["katz", "delta"])
def test_zero_treatment_successes_gives_minus_100_percent_and_nan_interval(method):
    # R = 0, so the log is -inf and the working SE is infinite: the interval
    # is undefined, but the point estimate is exactly -100%.
    result = lift(5, 100, 0, 100, method=method)

    assert result.relative_lift == pytest.approx(-1.0, abs=TOL, rel=0)
    for field in ("relative_se", "rel_ci_lower", "rel_ci_upper"):
        assert math.isnan(getattr(result, field)), field


# --- Invalid input -----------------------------------------------------------

VALID = {
    "successes_control": 40,
    "total_control": 100,
    "successes_treatment": 60,
    "total_treatment": 100,
}


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"total_control": 0}, "total_control must be positive"),
        ({"successes_treatment": -1}, "successes_treatment must be non-negative"),
        ({"successes_control": 101}, "cannot exceed"),
        ({"successes_control": 40.5}, "must be an integer"),
        ({"alpha": 1.5}, "alpha must be between 0 and 1"),
        ({"alpha": math.nan}, "alpha must be between 0 and 1"),
        ({"method": "wald"}, "method must be"),
    ],
)
def test_invalid_input_raises(override, message):
    with pytest.raises(ValueError, match=message):
        proportion_lift(**{**VALID, **override})
