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

TESTS_PER_SET = 20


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


def clump_groups(
    totals: np.ndarray,
    *,
    size: int | np.ndarray | None = None,
    blocks: int | np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (n_a, s_a, n_b, s_b): n_a clumps of size s_a, n_b of size s_b."""
    if (size is None) == (blocks is None):
        raise ValueError("Pass exactly one of size or blocks.")

    totals = np.asarray(totals)
    if size is not None:
        q, r = np.divmod(totals, size)
        s_a = np.broadcast_to(size, totals.shape)
        return q, s_a, np.ones_like(totals), r

    q, r = np.divmod(totals, blocks)
    return blocks - r, q, r, q + 1


def assign_counts(
    rng: np.random.Generator,
    groups: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    shares: np.ndarray,
) -> np.ndarray:
    """Assign clumps to arms at random; return (n_tests, k) user counts.

    ``groups`` is the output of clump_groups for tests that all have
    ``k = len(shares)`` arms. Group a is drawn before group b; the draw order is
    part of what a seed means.
    """
    n_a, s_a, n_b, s_b = groups
    # [:, None] lines each test's clump size up with its row of arm counts.
    counts_a = rng.multinomial(n_a, shares) * s_a[:, None]
    counts_b = rng.multinomial(n_b, shares) * s_b[:, None]
    return counts_a + counts_b


def simulate_statistics(
    rng: np.random.Generator, mechanism: str, arms: np.ndarray, totals: np.ndarray
) -> np.ndarray:
    """Simulate (n_sets, 20) tests and return their SRM statistics."""
    position = np.arange(TESTS_PER_SET)
    clumping = {
        "none": {"size": 1},
        "clumps_2": {"size": 2},
        "clumps_10": {"size": 10},
        "partial": {"size": np.where(position < 10, 2, 1)},
        "time_blocks": {"blocks": 1_000},
        "steady_loss": {"size": 1},
        "unequal_shares": {"size": 1},
        "one_broken": {"size": np.where(position == 0, 10, 1)},
    }
    groups = clump_groups(totals, **clumping[mechanism])

    statistics = np.empty(totals.shape)
    for k in np.unique(arms):
        mask = arms == k
        weights = np.ones(k)
        if mechanism == "unequal_shares":
            weights[-1] = 1.1
        counts = assign_counts(
            rng, tuple(g[mask] for g in groups), weights / weights.sum()
        )
        if mechanism == "steady_loss":
            counts[:, -1] -= rng.binomial(counts[:, -1], 0.01)
        statistics[mask] = srm_statistics(counts)
    return statistics


# Amendment 2, change 3, in the plan's order: scenario numbers depend on it.
MECHANISMS = (
    "none",
    "clumps_2",
    "clumps_10",
    "partial",
    "time_blocks",
    "steady_loss",
    "unequal_shares",
    "one_broken",
)
