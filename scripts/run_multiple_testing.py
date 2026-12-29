"""Multiple-testing check on Upworthy headline clicks.

Run from the repo root: uv run python -m scripts.run_multiple_testing
"""

from collections.abc import Sequence

import numpy as np
from scipy.stats import chi2

from experimentguard.multipletesting import adjust_pvalues

DEFAULT_ALPHA = 0.05
DEFAULT_N_REPEATS = 1_000


def click_pvalues(
    impressions: Sequence[int] | np.ndarray,
    clicks: Sequence[Sequence[int]] | np.ndarray,
) -> np.ndarray:
    """Chi-square p-value for each row of clicks: same click rate in every arm?

    impressions: one experiment, shape (arms,). clicks: shape (rows, arms).
    """
    imp = np.asarray(impressions, dtype=float)
    clk = np.asarray(clicks, dtype=float)
    if imp.ndim != 1 or imp.size < 2:
        raise ValueError(
            f"impressions must be 1D with at least 2 arms, got {imp.shape}"
        )
    if clk.ndim != 2 or clk.shape[1] != imp.size:
        raise ValueError(f"clicks must be 2D with {imp.size} columns, got {clk.shape}")
    if np.any(imp <= 0):
        raise ValueError("every arm must have positive impressions")
    if np.any((clk < 0) | (clk > imp[None, :])):
        raise ValueError("clicks must lie between 0 and impressions for every arm")

    total_imp = float(np.sum(imp))
    total_clk = np.sum(clk, axis=1)
    rate = total_clk / total_imp

    # Build both click and no-click cells (matches chi2_contingency w/o correction).
    exp_clk = rate[:, None] * imp[None, :]
    no_clk = imp[None, :] - clk
    exp_no_clk = (1.0 - rate)[:, None] * imp[None, :]

    stat = np.zeros(clk.shape[0], dtype=float)
    valid = (exp_clk > 0.0) & (exp_no_clk > 0.0)
    ok_rows = np.all(valid, axis=1)
    if np.any(ok_rows):
        x_clk = (clk[ok_rows] - exp_clk[ok_rows]) ** 2 / exp_clk[ok_rows]
        x_no_clk = (no_clk[ok_rows] - exp_no_clk[ok_rows]) ** 2 / exp_no_clk[ok_rows]
        stat[ok_rows] = np.sum(x_clk + x_no_clk, axis=1)

    df = imp.size - 1
    p_values = np.ones(clk.shape[0], dtype=float)
    nonzero_rows = (total_clk > 0) & (total_clk < total_imp)
    p_values[nonzero_rows] = chi2.sf(stat[nonzero_rows], df=df)
    return p_values


def is_eligible(
    impressions: Sequence[int] | np.ndarray,
    clicks: Sequence[int] | np.ndarray,
) -> bool:
    """At least 5 expected clicks in every arm, at the overall click rate."""
    imp = np.asarray(impressions, dtype=int)
    clk = np.asarray(clicks, dtype=int)
    if imp.ndim != 1 or clk.ndim != 1 or imp.shape != clk.shape or imp.size < 2:
        raise ValueError("impressions and clicks must be 1D with the same >= 2 length")
    total_clicks = clk.sum()
    # min(imp) * total_clicks / sum(imp) >= 5, in whole numbers to avoid rounding.
    return bool(total_clicks > 0 and imp.min() * total_clicks >= 5 * imp.sum())


def shuffle_clicks(
    impressions: Sequence[int] | np.ndarray,
    clicks: Sequence[int] | np.ndarray,
    *,
    n_repeats: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Share out the total clicks at random among the arms, n_repeats times."""
    imp = np.asarray(impressions, dtype=int)
    clk = np.asarray(clicks, dtype=int)
    if imp.ndim != 1 or clk.ndim != 1 or imp.shape != clk.shape:
        raise ValueError("impressions and clicks must be 1D with the same shape")
    total_clicks = int(np.sum(clk))
    return rng.multivariate_hypergeometric(imp, total_clicks, size=n_repeats)


def count_significant(
    p_values: Sequence[float] | np.ndarray,
    *,
    alpha: float = DEFAULT_ALPHA,
) -> dict[str, int]:
    """Number significant: uncorrected, Bonferroni, Holm and BH."""
    p = np.asarray(p_values, dtype=float)
    return {
        "uncorrected": int(np.sum(p < alpha)),
        "bonferroni": int(np.sum(adjust_pvalues(p, method="bonferroni") < alpha)),
        "holm": int(np.sum(adjust_pvalues(p, method="holm") < alpha)),
        "bh": int(np.sum(adjust_pvalues(p, method="bh") < alpha)),
    }
