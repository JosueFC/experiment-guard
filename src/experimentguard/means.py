"""Tests for differences between two means."""

import math

import numpy as np
from numpy.typing import ArrayLike
from scipy.stats import t

from experimentguard.results import ComparisonResult


def _as_sample(name: str, values: ArrayLike) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be 1-dimensional, got shape {arr.shape}")
    if arr.size < 2:
        raise ValueError(f"{name} must contain at least 2 observations, got {arr.size}")
    return arr


def welch_ttest(
    control: ArrayLike,
    treatment: ArrayLike,
    *,
    alpha: float = 0.05,
) -> ComparisonResult:
    """Two-sided Welch's t-test for the difference between two independent means.

    The estimand is mean(treatment) - mean(control).

    Args:
        control: One-dimensional sample of control observations.
        treatment: One-dimensional sample of treatment observations.
        alpha: The confidence interval has level 1 - alpha.

    Returns:
        A frozen :class:`ComparisonResult` with ``method="welch"`` and the
        Welch-Satterthwaite degrees of freedom in ``df``. When the standard
        error is zero (both samples constant), ``statistic``, ``df``, and
        ``p_value`` are NaN and the confidence interval collapses to
        ``difference``.

    Raises:
        ValueError: If either input is not 1-dimensional, has fewer than 2
            observations, or ``alpha`` is not strictly between 0 and 1.
    """
    # 1. Convert both inputs to float arrays
    ctrl = _as_sample("control", control)
    trt = _as_sample("treatment", treatment)

    # Written this way, NaN also fails the check.
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha}")

    # 2. Sample sizes and squared standard errors v = s^2 / n
    n_c = ctrl.size
    n_t = trt.size
    v_c = float(np.var(ctrl, ddof=1)) / n_c
    v_t = float(np.var(trt, ddof=1)) / n_t

    # 3. Difference (treatment - control), standard error, and t statistic
    difference = float(np.mean(trt) - np.mean(ctrl))
    se = math.sqrt(v_c + v_t)

    if se == 0:
        return ComparisonResult(
            method="welch",
            statistic=math.nan,
            df=math.nan,
            difference=difference,
            p_value=math.nan,
            ci_lower=difference,
            ci_upper=difference,
        )

    statistic = difference / se

    # 4. Welch-Satterthwaite degrees of freedom
    df = (v_c + v_t) ** 2 / (v_c**2 / (n_c - 1) + v_t**2 / (n_t - 1))

    # 5. Two-sided p-value and (1 - alpha) confidence interval
    # sf(x) = 1 - cdf(x), staying accurate far in the tail.
    p_value = float(2 * t.sf(abs(statistic), df=df))
    half_width = float(t.ppf(1 - alpha / 2, df=df)) * se

    # 6. Return ComparisonResult
    return ComparisonResult(
        method="welch",
        statistic=statistic,
        df=df,
        difference=difference,
        p_value=p_value,
        ci_lower=difference - half_width,
        ci_upper=difference + half_width,
    )
