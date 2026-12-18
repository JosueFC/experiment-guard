"""Sample size calculations for two-group experiments."""

import math

from scipy.stats import norm


def _sample_size_exact(p1: float, p2: float, *, alpha: float, power: float) -> float:
    """Unrounded per-group sample size using pooled H0 and unpooled H1 SEs."""
    if p1 == p2:
        raise ValueError(
            f"relative_mde is too small: the target rate equals the baseline rate "
            f"({p1}) in floating point, so there is no effect to detect"
        )
    z_alpha = float(norm.ppf(1 - alpha / 2))
    z_power = float(norm.ppf(power))
    p_bar = (p1 + p2) / 2
    delta = abs(p2 - p1)
    numerator = z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_power * math.sqrt(
        p1 * (1 - p1) + p2 * (1 - p2)
    )
    return (numerator / delta) ** 2


def sample_size_two_proportions(
    *,
    baseline_rate: float,
    relative_mde: float,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    """Required sample size per arm for a two-sided two-proportion z-test.

    Computes the equal-allocation sample size needed to detect a target
    relative lift ``relative_mde`` above ``baseline_rate`` (so
    ``p2 = baseline_rate * (1 + relative_mde)``) by solving
    ``|p2 - p1| = z_{1 - alpha/2} * SE_0 + z_{power} * SE_1`` for ``n``, where
    ``SE_0 = sqrt(2 * p_bar * (1 - p_bar) / n)`` uses the pooled rate under H0
    and ``SE_1 = sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n)`` uses the two
    separate rates under H1. The critical value is set where the null
    hypothesis is true (both arms share one rate), and power is measured where
    the alternative is true (the arms differ), so each term takes the variance
    of the hypothesis it describes. The result is rounded up with
    ``math.ceil`` so achieved power is at least ``power``.

    Why this can differ slightly from ``statsmodels``: ``NormalIndPower`` with
    Cohen's ``h = 2 * asin(sqrt(p2)) - 2 * asin(sqrt(p1))`` uses a
    variance-stabilizing arcsine transform, so it has no pooled-versus-unpooled
    split, and it solves the two-sided power equation including the tiny
    opposite-sign tail. This function is the larger of the two in every case we
    measured. Part of the gap comes from the pooled H0 variance, which exceeds
    the unpooled variance by exactly ``(p2 - p1)**2 / 2``. That alone adds about
    2.75 per group at ``alpha=0.05``, ``power=0.80`` (3,840.85 against 3,838.10
    when both terms use the unpooled variance). The rest is the difference
    between the two approximations of the binomial problem.

    Measured at 20% relative MDE (``alpha=0.05``, ``power=0.80``), ceiled per
    arm, with the exact relative gap:

    * ``p1 = 0.01 -> 0.012``: 42,693 vs. 42,607 (+0.20%)
    * ``p1 = 0.10 -> 0.120``: 3,841 vs. 3,835 (+0.16%)
    * ``p1 = 0.50 -> 0.600``: 388 vs. 388 (+0.04%)

    The relative gap is smallest near ``p = 0.50`` and grows near the ``0`` and
    ``1`` boundaries or for large relative lifts (for example, ``0.80 -> 0.96``
    is +11.4% and ``0.01 -> 0.05`` is +13.8%). The tests pin the 20% regime to
    within 0.5% and record the large-jump divergence separately.

    Args:
        baseline_rate: Baseline conversion rate ``p1``, strictly between 0
            and 1.
        relative_mde: Minimum detectable relative lift (for example ``0.20``
            for a 20% relative increase). Must be finite and positive, with
            ``baseline_rate * (1 + relative_mde) < 1``.
        alpha: Two-sided significance level, strictly between 0 and 1.
        power: Desired statistical power (``1 - beta``), strictly between 0
            and 1.

    Returns:
        Required sample size per group as a built-in ``int`` (rounded up).

    Raises:
        ValueError: If ``baseline_rate``, ``alpha``, or ``power`` is not
            strictly between 0 and 1; if ``relative_mde`` is not finite and
            positive; if ``baseline_rate * (1 + relative_mde) >= 1``; or if
            ``relative_mde`` is so small that the target rate equals the
            baseline rate in floating point.
    """
    # Written this way, NaN and +/-inf also fail the range checks.
    if not 0 < baseline_rate < 1:
        raise ValueError(f"baseline_rate must be between 0 and 1, got {baseline_rate}")
    if not (math.isfinite(relative_mde) and relative_mde > 0):
        raise ValueError(f"relative_mde must be positive, got {relative_mde}")
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha}")
    if not 0 < power < 1:
        raise ValueError(f"power must be between 0 and 1, got {power}")

    target_rate = baseline_rate * (1 + relative_mde)
    if target_rate >= 1:
        raise ValueError(
            "target rate baseline_rate * (1 + relative_mde) must be less than 1, "
            f"got {target_rate}"
        )

    return math.ceil(
        _sample_size_exact(baseline_rate, target_rate, alpha=alpha, power=power)
    )
