"""Tests for differences between two proportions."""

import math
import numbers
from dataclasses import dataclass

from scipy.stats import norm


@dataclass(frozen=True, slots=True)
class TwoProportionZTestResult:
    """Result of :func:`two_proportion_ztest`.

    Attributes:
        difference: Observed difference in proportions, treatment minus control
            (p1 - p0).
        z: z statistic for H0: p1 = p0. NaN when the standard error is zero.
        p_value: Two-sided p-value. NaN when the standard error is zero.
        ci_lower: Lower bound of the unpooled Wald confidence interval for
            p1 - p0.
        ci_upper: Upper bound of the same interval.
    """

    difference: float
    z: float
    p_value: float
    ci_lower: float
    ci_upper: float


def _check_count(name: str, value: object) -> int:
    # bool is a subclass of int, so it must be rejected explicitly.
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    return int(value)


def two_proportion_ztest(
    *,
    successes_control: int,
    total_control: int,
    successes_treatment: int,
    total_treatment: int,
    alpha: float = 0.05,
    pooled: bool = True,
) -> TwoProportionZTestResult:
    """Two-sided z-test for the difference between two independent proportions.

    The estimand is p1 - p0, treatment minus control, as in docs/ademp.md.

    Args:
        successes_control: Number of control units that converted.
        total_control: Number of control units.
        successes_treatment: Number of treatment units that converted.
        total_treatment: Number of treatment units.
        alpha: The confidence interval has level 1 - alpha.
        pooled: If True (default), the z statistic and p-value use the pooled
            standard error, as in statsmodels' ``proportions_ztest``. If False,
            they use the unpooled (Wald) standard error, which is the naive
            analysis pre-registered in docs/ademp.md. The confidence interval
            always uses the unpooled standard error.

    Returns:
        A frozen :class:`TwoProportionZTestResult`. When the standard error is
        zero (for example both arms at 0%), ``z`` and ``p_value`` are NaN.

    Raises:
        ValueError: If a count is not an integer, a total is not positive, a
            success count is negative or exceeds its total, or alpha is not
            strictly between 0 and 1.
    """
    x0 = _check_count("successes_control", successes_control)
    n0 = _check_count("total_control", total_control)
    x1 = _check_count("successes_treatment", successes_treatment)
    n1 = _check_count("total_treatment", total_treatment)

    for name, total in (("total_control", n0), ("total_treatment", n1)):
        if total <= 0:
            raise ValueError(f"{name} must be positive, got {total}")

    for arm, successes, total in (("control", x0, n0), ("treatment", x1, n1)):
        if successes < 0:
            raise ValueError(f"successes_{arm} must be non-negative, got {successes}")
        if successes > total:
            raise ValueError(
                f"successes_{arm} ({successes}) cannot exceed total_{arm} ({total})"
            )

    # Written this way, NaN also fails the check.
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha}")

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
    return TwoProportionZTestResult(
        difference=difference,
        z=z,
        p_value=p_value,
        ci_lower=difference - half_width,
        ci_upper=difference + half_width,
    )
