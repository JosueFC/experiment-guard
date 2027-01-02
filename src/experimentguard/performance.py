"""ADEMP performance measures and Monte Carlo standard errors."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

ALPHA = 0.05
# Null-calibration pass rule, core block (Amendment 1, change 3; Amendment 13).
TYPE_I_Z = 2.77
COVERAGE_Z = 3.11


@dataclass(frozen=True, slots=True)
class Measure:
    """One estimated performance measure and its Monte Carlo standard error."""

    value: float
    mcse: float


@dataclass(frozen=True, slots=True)
class AnalysisPerformance:
    """Summary of an analysis method across replications of one scenario."""

    n_sim: int
    bias: Measure
    empirical_se: Measure
    coverage: Measure
    rejection: Measure
    n_nonfinite: int
    n_no_interval: int


def passes_pass_rule(*, n_hits: int, n_sim: int, nominal: float, z: float) -> bool:
    """Return True if n_hits / n_sim lies within z nominal SEs of nominal."""
    se = math.sqrt(nominal * (1.0 - nominal) / n_sim)
    rate = n_hits / n_sim
    return abs(rate - nominal) <= z * se


def summarize_analysis(
    *,
    theta: float,
    estimate: Sequence[float],
    standard_error: Sequence[float],
    ci_lower: Sequence[float],
    ci_upper: Sequence[float],
    p_value: Sequence[float],
) -> AnalysisPerformance:
    """Compute bias, empirical SE, coverage, and rejection rate with MCSEs.

    Every replication stays in ``n_sim``. One with a non-finite p-value never
    rejects. One with a missing (non-finite) interval never covers. A zero
    standard error counts as both, even when ``[0, 0]`` contains ``theta``.
    ``n_nonfinite`` counts replications with either problem.
    """
    est = np.asarray(estimate, dtype=float)
    se = np.asarray(standard_error, dtype=float)
    lo = np.asarray(ci_lower, dtype=float)
    hi = np.asarray(ci_upper, dtype=float)
    pval = np.asarray(p_value, dtype=float)

    n = est.size
    if any(arr.shape != (n,) for arr in (se, lo, hi, pval)):
        raise ValueError("all input sequences must have the same length")
    if n < 2:
        raise ValueError(f"need at least 2 replications, got {n}")
    if not math.isfinite(theta):
        raise ValueError(f"theta must be finite, got {theta}")
    if not np.all(np.isfinite(est)):
        raise ValueError("all estimates must be finite")

    no_p_value = (se == 0.0) | ~np.isfinite(pval)
    no_interval = (se == 0.0) | ~np.isfinite(lo) | ~np.isfinite(hi)
    n_no_interval = int(np.sum(no_interval))
    n_nonfinite = int(np.sum(no_p_value | no_interval))

    mean_est = float(np.mean(est))
    bias_val = mean_est - theta
    emp_se_val = float(np.std(est, ddof=1))

    bias_mcse = emp_se_val / math.sqrt(n)
    emp_se_mcse = emp_se_val / math.sqrt(2.0 * (n - 1))

    covers = ~no_interval & (lo <= theta) & (theta <= hi)
    cov_val = float(np.mean(covers))
    cov_mcse = math.sqrt(cov_val * (1.0 - cov_val) / n)

    rejects = ~no_p_value & (pval < ALPHA)
    rej_val = float(np.mean(rejects))
    rej_mcse = math.sqrt(rej_val * (1.0 - rej_val) / n)

    return AnalysisPerformance(
        n_sim=n,
        bias=Measure(value=bias_val, mcse=bias_mcse),
        empirical_se=Measure(value=emp_se_val, mcse=emp_se_mcse),
        coverage=Measure(value=cov_val, mcse=cov_mcse),
        rejection=Measure(value=rej_val, mcse=rej_mcse),
        n_nonfinite=n_nonfinite,
        n_no_interval=n_no_interval,
    )


def summarize_flags(flagged: Sequence[bool] | np.ndarray) -> Measure:
    """Compute the proportion of flagged replications and its MCSE.

    Accepts only boolean values so missing values (``None``) or floats fail
    loudly instead of coercing silently.
    """
    arr = np.asarray(flagged)
    if arr.ndim != 1:
        raise ValueError(f"flagged must be 1-D, got shape {arr.shape}")
    if arr.size == 0:
        raise ValueError("flagged must not be empty")
    if arr.dtype != np.bool_:
        raise ValueError(f"flagged must contain only booleans, got dtype {arr.dtype}")

    n = int(arr.size)
    rate = float(np.mean(arr))
    mcse = math.sqrt(rate * (1.0 - rate) / n)
    return Measure(value=rate, mcse=mcse)


def srm_role(*, treatment_loss: float, cluster_size: int) -> str:
    """Return the interpretation role of the SRM flag for a scenario.

    With ``cluster_size > 1``, clumping alone inflates the SRM rate so it is
    reported as ``"firing"`` regardless of ``treatment_loss``.
    """
    if cluster_size > 1:
        return "firing"
    if treatment_loss > 0:
        return "detection"
    return "false_alarm"


def peeking_role(*, n_looks: int) -> str:
    """Return the interpretation role of the peeking flag for a scenario.

    The peeking check reads the planned ``n_looks`` directly, so its rate is
    0 or 1 by construction.
    """
    if n_looks > 1:
        return "detection"
    return "false_alarm"
