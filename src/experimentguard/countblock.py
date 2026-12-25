"""Count-only simulation block, scenarios 271-286 (docs/ademp.md, Amendment 2).

Choices the plan leaves open, fixed before any scenario was run:

- Arms and total impressions are drawn as a pair from the same real test.
- Mechanism 6 always takes the loss from the last arm. Arms are interchangeable
  before the loss, so this is equivalent to choosing one at random.
- The pass rule uses the MCSE at the nominal rate.
"""

import numpy as np
from scipy.stats import chi2

# Same thresholds as pooled_dispersion_check and imbalance_count_check in
# setlevel.py. Upworthy runs through those functions, so the tests check that
# both paths reach the same decisions.
POOLED_ALPHA = 0.01
IMBALANCED_P = 0.5


def srm_statistics(counts: np.ndarray) -> np.ndarray:
    """Equal-share SRM chi-square per row of an (n_tests, k) count array."""
    # keepdims gives shape (n_tests, 1), so each row uses its own total.
    expected = counts.sum(axis=1, keepdims=True) / counts.shape[1]
    return ((counts - expected) ** 2 / expected).sum(axis=1)


def set_decisions(
    statistics: np.ndarray, df: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return (pooled_flagged, n_imbalanced) per row of (n_sets, 20) arrays."""
    pooled_p = chi2.sf(statistics.sum(axis=1), df.sum(axis=1))
    n_imbalanced = (chi2.sf(statistics, df) < IMBALANCED_P).sum(axis=1)
    return pooled_p < POOLED_ALPHA, n_imbalanced
