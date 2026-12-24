"""Set-level checks for excess count dispersion (docs/ademp.md, Amendment 2)."""

import numbers
from collections.abc import Sequence
from dataclasses import dataclass

from scipy.stats import binom, chi2

from experimentguard.srm import srm_check

# Exact sentence from docs/ademp.md, Amendment 2, change 2.
CLAIM_MESSAGE = (
    "Counts in this set vary more than independent, equal-probability "
    "assignment allows. Possible causes include clumped assignment, "
    "arm-specific loss and unequal intended shares. Counts alone cannot say "
    "which."
)


@dataclass(frozen=True, slots=True)
class PooledDispersionResult:
    """Result of the pooled SRM chi-square dispersion check."""

    statistic: float
    df: int
    phi: float
    p_value: float
    flagged: bool
    message: str | None


@dataclass(frozen=True, slots=True)
class ImbalanceCountResult:
    """Result of the 20-test imbalanced-count binomial check."""

    n_imbalanced: int
    p_value: float
    flagged: bool
    message: str | None


def eligible_tests(
    experiments: Sequence[Sequence[int]],
    *,
    min_expected: float = 5,
) -> tuple[list[Sequence[int]], int]:
    """Return (kept, n_excluded).

    Under equal shares, each arm's expected count is sum(counts) / len(counts).
    Tests with fewer than two arms are also excluded.
    """
    kept: list[Sequence[int]] = []
    n_excluded = 0
    for counts in experiments:
        if len(counts) >= 2 and sum(counts) / len(counts) >= min_expected:
            kept.append(counts)
        else:
            n_excluded += 1
    return kept, n_excluded


def _require_eligible(experiments: Sequence[Sequence[int]]) -> list[Sequence[int]]:
    """Raise ValueError for empty input or any ineligible test."""
    items = list(experiments)
    if not items:
        raise ValueError("experiments must not be empty")
    kept, n_excluded = eligible_tests(items)
    if n_excluded:
        raise ValueError(
            f"{n_excluded} experiment(s) ineligible (expected count per arm "
            "below 5 or fewer than 2 arms); filter with eligible_tests() first"
        )
    return kept


def pooled_dispersion_check(
    experiments: Sequence[Sequence[int]],
    *,
    alpha: float = 0.01,
) -> PooledDispersionResult:
    """Sum per-test SRM chi-squares and compare on the summed df."""
    if isinstance(alpha, bool) or not isinstance(alpha, numbers.Real):
        raise ValueError(f"alpha must be between 0 and 1, got {alpha!r}")
    alpha_f = float(alpha)
    if not 0 < alpha_f < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha!r}")

    kept = _require_eligible(experiments)
    results = [srm_check(counts) for counts in kept]
    statistic = float(sum(r.statistic for r in results))
    df = int(sum(r.df for r in results))
    phi = statistic / df
    # sf stays accurate far in the tail where 1 - cdf rounds to 0.0.
    p_value = float(chi2.sf(statistic, df=df))
    flagged = bool(p_value < alpha_f)
    return PooledDispersionResult(
        statistic=statistic,
        df=df,
        phi=float(phi),
        p_value=p_value,
        flagged=flagged,
        message=CLAIM_MESSAGE if flagged else None,
    )


def imbalance_count_check(
    experiments: Sequence[Sequence[int]],
) -> ImbalanceCountResult:
    """Count tests with SRM p < 0.5 among exactly 20."""
    kept = _require_eligible(experiments)
    if len(kept) != 20:
        raise ValueError(
            f"imbalance_count_check requires exactly 20 tests, got {len(kept)}"
        )

    n_imbalanced = sum(srm_check(counts).p_value < 0.5 for counts in kept)
    # Subtract 1 because binom.sf(k, ...) returns P(X > k), not P(X >= k).
    p_value = float(binom.sf(n_imbalanced - 1, 20, 0.5))
    flagged = bool(n_imbalanced >= 16)
    return ImbalanceCountResult(
        n_imbalanced=int(n_imbalanced),
        p_value=p_value,
        flagged=flagged,
        message=CLAIM_MESSAGE if flagged else None,
    )
