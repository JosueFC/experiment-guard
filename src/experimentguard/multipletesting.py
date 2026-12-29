"""Multiple-testing p-value adjustments: Bonferroni, Holm, and Benjamini-Hochberg."""

from collections.abc import Sequence

import numpy as np

_VALID_METHODS = ("bonferroni", "holm", "bh")


def adjust_pvalues(
    p_values: Sequence[float] | np.ndarray,
    *,
    method: str,
) -> np.ndarray:
    """Adjusted p-values: 'bonferroni', 'holm' or 'bh', in the input order.

    Pass every test that was run, not only the significant ones. A test is
    significant at level alpha if its adjusted p-value is at most alpha.

    Bonferroni and Holm control the chance of any false positive. 'bh'
    (Benjamini-Hochberg) controls the expected share of false positives among the
    significant results, for independent or positively dependent tests. No method
    repairs p-values that were not valid to begin with, for example after peeking.
    """
    if method not in _VALID_METHODS:
        raise ValueError(f"method must be one of {_VALID_METHODS}, got {method!r}")

    p = np.asarray(p_values, dtype=float)
    if p.ndim != 1:
        raise ValueError(f"p_values must be 1-dimensional, got shape {p.shape}")
    if p.size == 0:
        raise ValueError("p_values must not be empty")
    if not np.all(np.isfinite(p)):
        raise ValueError("p_values must not contain NaN or infinite values")
    if np.any((p < 0.0) | (p > 1.0)):
        raise ValueError("all p_values must lie between 0 and 1 inclusive")

    m = p.size
    if method == "bonferroni":
        return np.minimum(p * m, 1.0)

    order = np.argsort(p, kind="mergesort")
    p_sorted = p[order]
    ranks = np.arange(1, m + 1, dtype=float)

    if method == "holm":
        # Step-down: multiply sorted p_(i) by (m - i + 1), take cumulative max.
        adjusted_sorted = np.minimum(
            np.maximum.accumulate(p_sorted * (m - ranks + 1.0)), 1.0
        )
    else:  # method == "bh"
        # Step-up: multiply sorted p_(i) by m / i, take reverse cumulative min.
        adjusted_sorted = np.minimum(
            np.minimum.accumulate((p_sorted * (m / ranks))[::-1])[::-1], 1.0
        )

    adjusted = np.empty(m, dtype=float)
    adjusted[order] = adjusted_sorted
    return adjusted
