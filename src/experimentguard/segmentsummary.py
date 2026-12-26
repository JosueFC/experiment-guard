"""Summarise one formed Upworthy segment (docs/ademp.md, Amendment 4)."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import binomtest

from experimentguard.setformation import SegmentSets
from experimentguard.setlevel import imbalance_count_check, pooled_dispersion_check

N_RESAMPLES = 10_000
RUN_LENGTH = 4
MIN_SETS_FOR_PHI_CI = 20
MIN_SETS_FOR_FULL_PHI_CI = 52
_NAN_CI = (math.nan, math.nan)


@dataclass(frozen=True, slots=True)
class CheckSummary:
    """Flagged count, share, and exact Clopper-Pearson 95% CI for one check."""

    n_flagged: int
    share: float
    ci: tuple[float, float]


@dataclass(frozen=True, slots=True)
class SegmentSummary:
    """Complete-set summary statistics and intervals for one segment."""

    n_sets: int
    n_dropped: int
    n_excluded: int
    pooled: CheckSummary
    count: CheckSummary
    phi: float
    phi_ci: tuple[float, float]
    phi_run_ci: tuple[float, float]
    # True for 20 to 51 sets (Amendment 4, change 5).
    phi_ci_approximate: bool


def resample_indices(
    n_sets: int,
    n_resamples: int,
    run_length: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Return (n_resamples, n_sets) indices drawn in circular runs."""
    if n_sets <= 0:
        raise ValueError(f"n_sets must be positive, got {n_sets}")
    if n_resamples <= 0:
        raise ValueError(f"n_resamples must be positive, got {n_resamples}")
    if run_length <= 0:
        raise ValueError(f"run_length must be positive, got {run_length}")

    n_runs = math.ceil(n_sets / run_length)
    starts = rng.integers(0, n_sets, size=(n_resamples, n_runs))
    offsets = np.arange(run_length)
    return ((starts[:, :, None] + offsets) % n_sets).reshape(n_resamples, -1)[
        :, :n_sets
    ]


def _check_summary(n_flagged: int, n_sets: int) -> CheckSummary:
    if n_sets == 0:
        return CheckSummary(n_flagged=0, share=math.nan, ci=_NAN_CI)
    interval = binomtest(n_flagged, n_sets).proportion_ci(
        confidence_level=0.95, method="exact"
    )
    return CheckSummary(
        n_flagged=n_flagged,
        share=n_flagged / n_sets,
        ci=(float(interval.low), float(interval.high)),
    )


def _bootstrap_phi_ci(
    statistics: np.ndarray,
    dfs: np.ndarray,
    *,
    run_length: int,
    rng: np.random.Generator,
) -> tuple[float, float]:
    indices = resample_indices(len(statistics), N_RESAMPLES, run_length, rng)
    # Ratio of resampled sums (Sigma X / Sigma df), not mean of per-set phis.
    phis = statistics[indices].sum(axis=1) / dfs[indices].sum(axis=1)
    low, high = np.quantile(phis, [0.025, 0.975], method="linear")
    return (float(low), float(high))


def summarise_segment(
    segment: SegmentSets,
    *,
    rng: np.random.Generator,
    run_rng: np.random.Generator,
) -> SegmentSummary:
    """Summarise one segment's complete sets (Amendment 3 ch. 3, Amendment 4)."""
    n_sets = len(segment.sets)
    n_dropped = len(segment.dropped)
    n_excluded = segment.n_excluded

    if n_sets == 0:
        empty = _check_summary(0, 0)
        return SegmentSummary(
            n_sets=0,
            n_dropped=n_dropped,
            n_excluded=n_excluded,
            pooled=empty,
            count=empty,
            phi=math.nan,
            phi_ci=_NAN_CI,
            phi_run_ci=_NAN_CI,
            phi_ci_approximate=False,
        )

    set_stats = np.empty(n_sets, dtype=float)
    set_dfs = np.empty(n_sets, dtype=float)
    n_pooled_flagged = 0
    n_count_flagged = 0

    for i, test_set in enumerate(segment.sets):
        counts = [record.arm_counts for record in test_set]
        pooled_res = pooled_dispersion_check(counts)
        count_res = imbalance_count_check(counts)
        set_stats[i] = pooled_res.statistic
        set_dfs[i] = pooled_res.df
        n_pooled_flagged += int(pooled_res.flagged)
        n_count_flagged += int(count_res.flagged)

    phi = float(set_stats.sum() / set_dfs.sum())
    if n_sets < MIN_SETS_FOR_PHI_CI:
        phi_ci = _NAN_CI
        phi_run_ci = _NAN_CI
        approximate = False
    else:
        phi_ci = _bootstrap_phi_ci(set_stats, set_dfs, run_length=1, rng=rng)
        phi_run_ci = _bootstrap_phi_ci(
            set_stats, set_dfs, run_length=RUN_LENGTH, rng=run_rng
        )
        approximate = n_sets < MIN_SETS_FOR_FULL_PHI_CI

    return SegmentSummary(
        n_sets=n_sets,
        n_dropped=n_dropped,
        n_excluded=n_excluded,
        pooled=_check_summary(n_pooled_flagged, n_sets),
        count=_check_summary(n_count_flagged, n_sets),
        phi=phi,
        phi_ci=phi_ci,
        phi_run_ci=phi_run_ci,
        phi_ci_approximate=approximate,
    )
