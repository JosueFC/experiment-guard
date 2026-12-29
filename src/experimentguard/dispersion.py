"""Count-dispersion check for clumped assignment (docs/ademp.md, Amendment 1)."""

import warnings
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.stats import chi2


@dataclass(frozen=True, slots=True)
class DispersionResult:
    statistic: float
    df: int
    p_value: float
    alpha: float
    flagged: bool


def count_dispersion_test(
    control_counts: Sequence[int],
    treatment_counts: Sequence[int],
    *,
    alpha: float = 0.01,
) -> DispersionResult:
    """Test for overdispersion of arm-count imbalance across experiments.

    Detects clumped assignment (or other sources of excess spread in the
    signed arm-imbalance z-scores) across independent experiments, where the
    per-experiment statistic fluctuates more than independent 50/50 coin flips
    allow.

    Because the sample variance centers on the mean z-score across the batch,
    a steady allocation loss shared across equal-sized experiments shifts
    every z by the same amount and cancels out instead of triggering this
    check. (If experiment sizes vary widely, a steady loss scales each shift
    with sqrt(n) and does not cancel completely.)

    Covers two-arm 50/50 experiments only.

    .. deprecated:: 0.2.0
        Use :func:`pooled_dispersion_check`, which accepts two or more arms. This
        function will be removed in 1.0.
    """
    warnings.warn(
        "count_dispersion_test is deprecated and will be removed in 1.0; "
        "use pooled_dispersion_check instead",
        DeprecationWarning,
        stacklevel=2,
    )
    ctrl = np.asarray(control_counts, dtype=float)
    trt = np.asarray(treatment_counts, dtype=float)

    if ctrl.ndim != 1 or ctrl.shape != trt.shape:
        raise ValueError("control and treatment counts must be 1-D, equal length")
    if ctrl.size < 2:
        raise ValueError("need at least 2 experiments")
    if not (np.isfinite(ctrl).all() and np.isfinite(trt).all()):
        raise ValueError("counts must be finite")
    if (ctrl < 0).any() or (trt < 0).any():
        raise ValueError("counts must be non-negative")
    if (ctrl + trt == 0).any():
        raise ValueError("every experiment's total count must be positive")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")

    z = (trt - ctrl) / np.sqrt(trt + ctrl)

    df = z.size - 1
    statistic = df * np.var(z, ddof=1)

    p_value = chi2.sf(statistic, df=df)

    return DispersionResult(
        statistic=float(statistic),
        df=int(df),
        p_value=float(p_value),
        alpha=float(alpha),
        flagged=bool(p_value < alpha),
    )
