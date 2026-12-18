"""Absolute and relative lift for two proportions."""

import math
from dataclasses import dataclass
from typing import Literal

from scipy.stats import norm

from experimentguard._validation import validate_proportion_inputs

LiftMethod = Literal["katz", "delta"]


@dataclass(frozen=True, slots=True)
class LiftResult:
    method: LiftMethod
    absolute_lift: float
    abs_ci_lower: float
    abs_ci_upper: float
    relative_lift: float
    relative_se: float
    rel_ci_lower: float
    rel_ci_upper: float


def proportion_lift(
    *,
    successes_control: int,
    total_control: int,
    successes_treatment: int,
    total_treatment: int,
    alpha: float = 0.05,
    method: LiftMethod = "katz",
) -> LiftResult:
    """Absolute and relative lift (treatment vs control) with intervals."""
    x0, n0, x1, n1 = validate_proportion_inputs(
        successes_control=successes_control,
        total_control=total_control,
        successes_treatment=successes_treatment,
        total_treatment=total_treatment,
        alpha=alpha,
    )
    if method not in ("katz", "delta"):
        raise ValueError(f"method must be 'katz' or 'delta', got {method!r}")

    p0 = x0 / n0
    p1 = x1 / n1
    z = float(norm.ppf(1 - alpha / 2))
    abs_lift = p1 - p0
    abs_se = math.sqrt(p0 * (1 - p0) / n0 + p1 * (1 - p1) / n1)
    abs_hw = z * abs_se

    nan = math.nan
    if x0 == 0:
        rel_lift = nan
        rel_se = nan
        rel_ci_lower = nan
        rel_ci_upper = nan
    elif x1 == 0:
        rel_lift = -1.0
        rel_se = nan
        rel_ci_lower = nan
        rel_ci_upper = nan
    else:
        ratio = p1 / p0
        se_log = math.sqrt((1 - p1) / (n1 * p1) + (1 - p0) / (n0 * p0))
        rel_lift = ratio - 1.0
        rel_se = ratio * se_log
        if method == "delta":
            rel_hw = z * rel_se
            rel_ci_lower = ratio - rel_hw - 1.0
            rel_ci_upper = ratio + rel_hw - 1.0
        else:
            log_r = math.log(ratio)
            log_hw = z * se_log
            rel_ci_lower = math.exp(log_r - log_hw) - 1.0
            rel_ci_upper = math.exp(log_r + log_hw) - 1.0

    return LiftResult(
        method=method,
        absolute_lift=abs_lift,
        abs_ci_lower=abs_lift - abs_hw,
        abs_ci_upper=abs_lift + abs_hw,
        relative_lift=rel_lift,
        relative_se=rel_se,
        rel_ci_lower=rel_ci_lower,
        rel_ci_upper=rel_ci_upper,
    )
