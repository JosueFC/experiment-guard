"""Simulate peeking inflation and flag uncorrected repeated looks."""

import math
import numbers
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm


@dataclass(frozen=True, slots=True)
class PeekingRate:
    """Result of simulating repeated peeking in an A/A test."""

    false_positive_rate: float
    mcse: float
    n_sim: int
    n_looks: int
    alpha: float


@dataclass(frozen=True, slots=True)
class PeekingCheckResult:
    """Result of checking whether an analysis has uncorrected repeated looks."""

    flagged: bool
    n_looks: int
    corrected: bool
    message: str


def _validate_positive_int(value: object, *, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise ValueError(f"{name} must be a positive integer, got {value!r}")
    if value < 1:
        raise ValueError(f"{name} must be at least 1, got {value!r}")
    return int(value)


def _two_proportion_pvalues(
    conv_a: np.ndarray,
    n_a: np.ndarray,
    conv_b: np.ndarray,
    n_b: np.ndarray,
) -> np.ndarray:
    """Vectorized two-sided p-values of the unpooled two-proportion z-test.

    Matches ``two_proportion_ztest`` with its default settings. A look with an
    empty arm or a zero standard error (for example, no conversions yet) cannot
    be tested, so it gets p = 1.0 and never stops an experiment.
    """
    shape = conv_a.shape
    has_users = (n_a > 0) & (n_b > 0)
    p_a = np.divide(conv_a, n_a, out=np.zeros(shape), where=has_users)
    p_b = np.divide(conv_b, n_b, out=np.zeros(shape), where=has_users)
    var_a = np.divide(p_a * (1.0 - p_a), n_a, out=np.zeros(shape), where=has_users)
    var_b = np.divide(p_b * (1.0 - p_b), n_b, out=np.zeros(shape), where=has_users)
    se = np.sqrt(var_a + var_b)
    z = np.divide(p_a - p_b, se, out=np.zeros(shape), where=se > 0.0)
    return 2.0 * norm.sf(np.abs(z))


def _cumulative_counts(
    baseline_rate: float,
    n_per_arm: int,
    n_looks: int,
    n_sim: int,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return cumulative conv_a, n_a, conv_b and n_b at every look.

    Each array has one row per experiment and one column per look. Look k comes
    after 2n * k / K users in total, each assigned to an arm at random
    (docs/ademp.md, Amendment 1, change 6).
    """
    batch_size = 2 * n_per_arm // n_looks
    n_a_batch = rng.binomial(batch_size, 0.5, size=(n_sim, n_looks))
    n_b_batch = batch_size - n_a_batch
    conv_a_batch = rng.binomial(n_a_batch, baseline_rate)
    conv_b_batch = rng.binomial(n_b_batch, baseline_rate)
    return (
        np.cumsum(conv_a_batch, axis=1),
        np.cumsum(n_a_batch, axis=1),
        np.cumsum(conv_b_batch, axis=1),
        np.cumsum(n_b_batch, axis=1),
    )


def peeking_false_positive_rate(
    *,
    baseline_rate: float,
    n_per_arm: int,
    n_looks: int,
    n_sim: int,
    alpha: float = 0.05,
    seed: int | np.random.SeedSequence,
) -> PeekingRate:
    """Simulated chance that an A/A test reaches p < alpha at any look."""
    if (
        isinstance(baseline_rate, bool)
        or not math.isfinite(baseline_rate)
        or not (0.0 <= baseline_rate <= 1.0)
    ):
        raise ValueError(
            f"baseline_rate must be between 0 and 1, got {baseline_rate!r}"
        )
    n_arm = _validate_positive_int(n_per_arm, name="n_per_arm")
    looks = _validate_positive_int(n_looks, name="n_looks")
    sims = _validate_positive_int(n_sim, name="n_sim")
    if isinstance(alpha, bool) or not math.isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be between 0 and 1, got {alpha!r}")
    if (2 * n_arm) % looks != 0:
        raise ValueError(
            f"2 * n_per_arm ({2 * n_arm}) must be divisible by n_looks ({looks})"
        )

    rng = np.random.default_rng(seed)
    conv_a, n_a, conv_b, n_b = _cumulative_counts(
        baseline_rate, n_arm, looks, sims, rng
    )
    p_values = _two_proportion_pvalues(conv_a, n_a, conv_b, n_b)
    rejected_any = np.any(p_values < alpha, axis=1)
    rate = float(rejected_any.mean())
    mcse = float(math.sqrt(rate * (1.0 - rate) / sims))
    return PeekingRate(
        false_positive_rate=rate,
        mcse=mcse,
        n_sim=sims,
        n_looks=looks,
        alpha=float(alpha),
    )


def peeking_check(n_looks: int, *, corrected: bool = False) -> PeekingCheckResult:
    """Flag an analysis with more than one uncorrected look.

    The check relies on the number of looks it is given. It cannot find looks that
    nobody reported, and final counts alone cannot prove them.
    """
    looks = _validate_positive_int(n_looks, name="n_looks")
    if not isinstance(corrected, bool):
        raise ValueError(f"corrected must be a bool, got {corrected!r}")

    if looks == 1:
        return PeekingCheckResult(
            flagged=False,
            n_looks=looks,
            corrected=corrected,
            message="One reported look: no peeking inflation if that is correct.",
        )
    if corrected:
        return PeekingCheckResult(
            flagged=False,
            n_looks=looks,
            corrected=True,
            message=f"{looks} looks with a sequential correction applied.",
        )
    return PeekingCheckResult(
        flagged=True,
        n_looks=looks,
        corrected=False,
        message=(
            f"Uncorrected peeking across {looks} looks inflates the false-positive "
            "rate above the nominal alpha."
        ),
    )
