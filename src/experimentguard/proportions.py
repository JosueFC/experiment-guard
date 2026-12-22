"""Tests for differences between two proportions."""

import math

from scipy.stats import norm

from experimentguard._validation import validate_proportion_inputs
from experimentguard.results import ComparisonResult


def two_proportion_ztest(
    *,
    successes_control: int,
    total_control: int,
    successes_treatment: int,
    total_treatment: int,
    alpha: float = 0.05,
    pooled: bool = False,
) -> ComparisonResult:
    """Two-sided z-test for the difference between two independent proportions.

    The estimand is p1 - p0, treatment minus control, as in docs/ademp.md.

    Args:
        successes_control: Number of control units that converted.
        total_control: Number of control units.
        successes_treatment: Number of treatment units that converted.
        total_treatment: Number of treatment units.
        alpha: The confidence interval has level 1 - alpha.
        pooled: If False (default), the z statistic and p-value use the
            unpooled (Wald) standard error, matching the returned interval so
            both agree on significance at ``alpha`` (when the standard error is
            positive); this is the naive analysis pre-registered in
            docs/ademp.md. If True, they use the pooled standard error, as in
            statsmodels' ``proportions_ztest``, which assumes a shared rate
            under the null and can disagree with the interval near ``alpha``,
            especially with unequal arm sizes. The confidence interval always
            uses the unpooled standard error.

    Returns:
        A frozen :class:`ComparisonResult` with ``method="z"`` and ``df=None``.
        When both observed rates are 0% or 100% (including 0% vs 100%), the
        unpooled standard error is zero: the interval collapses to the observed
        difference and, with pooled=False, ``statistic`` and ``p_value`` are
        NaN.

    Raises:
        ValueError: If a count is not an integer, a total is not positive, a
            success count is negative or exceeds its total, or alpha is not
            strictly between 0 and 1.
    """
    x0, n0, x1, n1 = validate_proportion_inputs(
        successes_control=successes_control,
        total_control=total_control,
        successes_treatment=successes_treatment,
        total_treatment=total_treatment,
        alpha=alpha,
    )

    p0 = x0 / n0
    p1 = x1 / n1
    difference = p1 - p0

    se_unpooled = math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
    if pooled:
        p_pool = (x0 + x1) / (n0 + n1)
        se_test = math.sqrt(p_pool * (1 - p_pool) * (1 / n0 + 1 / n1))
    else:
        se_test = se_unpooled

    if se_test == 0:
        z = math.nan
        p_value = math.nan
    else:
        z = difference / se_test
        # sf(z) = 1 - cdf(z), but stays accurate far in the tail.
        p_value = float(2 * norm.sf(abs(z)))

    half_width = float(norm.ppf(1 - alpha / 2)) * se_unpooled
    return ComparisonResult(
        method="z",
        statistic=z,
        df=None,
        difference=difference,
        p_value=p_value,
        ci_lower=difference - half_width,
        ci_upper=difference + half_width,
        alpha=alpha,
        se=se_unpooled,
        pooled=pooled,
    )
