"""Percentile bootstrap confidence interval for the difference of two means."""

import numbers
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from experimentguard.means import _as_sample

# Target element count per chunk. One chunk holds an int64 index matrix and a
# gathered float64 array of this many elements each (~64 MB apiece, ~128 MB
# peak), e.g. 800 resamples per chunk at n = 10,000. Read at call time so tests
# can monkeypatch it; chunk size and draw order are part of what a seed means.
_CHUNK_ELEMENTS = 8_000_000


@dataclass(frozen=True, slots=True)
class BootstrapResult:
    """Result of :func:`bootstrap_diff_means`.

    Attributes:
        difference: Observed difference in means, treatment minus control.
        ci_lower: Lower bound of the percentile bootstrap interval.
        ci_upper: Upper bound of the percentile bootstrap interval.
        n_resamples: Number of bootstrap resamples used.
        alpha: Significance level; the interval covers the central ``1 - alpha``.
    """

    difference: float
    ci_lower: float
    ci_upper: float
    n_resamples: int
    alpha: float


def _as_finite_sample(name: str, values: ArrayLike) -> np.ndarray:
    arr = _as_sample(name, values)
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must contain only finite values")
    return arr


def _chunk_means(rng: np.random.Generator, sample: np.ndarray, k: int) -> np.ndarray:
    idx = rng.integers(0, sample.size, size=(k, sample.size))
    return sample[idx].mean(axis=1)


def _bootstrap_differences(
    control: np.ndarray,
    treatment: np.ndarray,
    n_resamples: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Return ``mean(treatment*) - mean(control*)`` for each of the resamples.

    Each arm is resampled independently with replacement. Resamples are drawn
    in chunks so memory stays bounded by ``_CHUNK_ELEMENTS``, not by
    ``n_resamples * n``.
    """
    chunk_size = max(1, _CHUNK_ELEMENTS // max(control.size, treatment.size))

    diffs = np.empty(n_resamples, dtype=float)
    for start in range(0, n_resamples, chunk_size):
        k = min(chunk_size, n_resamples - start)
        ctrl_means = _chunk_means(rng, control, k)
        trt_means = _chunk_means(rng, treatment, k)
        diffs[start : start + k] = trt_means - ctrl_means
    return diffs


def bootstrap_diff_means(
    control: ArrayLike,
    treatment: ArrayLike,
    *,
    n_resamples: int = 10_000,
    alpha: float = 0.05,
    seed: int | np.random.Generator | None = None,
) -> BootstrapResult:
    """Percentile bootstrap CI for ``mean(treatment) - mean(control)``.

    Resamples each arm independently with replacement in memory-bounded chunks
    and returns the ``alpha / 2`` and ``1 - alpha / 2`` empirical quantiles of
    the resampled differences.

    Args:
        control: One-dimensional sample of finite control observations.
        treatment: One-dimensional sample of finite treatment observations.
        n_resamples: Number of bootstrap resamples (B). Must be a positive
            integer.
        alpha: Significance level, strictly between 0 and 1.
        seed: Seed or random generator passed to ``np.random.default_rng``.
            Passing an ``int`` creates a fresh generator (identical calls repeat
            the same bounds); passing an existing ``Generator`` uses it
            directly and advances its state across calls.

    Returns:
        A frozen :class:`BootstrapResult` with plain Python ``float`` and
        ``int`` fields.

    Raises:
        ValueError: If either sample is not 1-dimensional, has fewer than 2
            observations, or contains non-finite values; if ``n_resamples`` is
            not a positive integer; or if ``alpha`` is not strictly between 0
            and 1.
    """
    ctrl = _as_finite_sample("control", control)
    trt = _as_finite_sample("treatment", treatment)

    if isinstance(n_resamples, bool) or not isinstance(n_resamples, numbers.Integral):
        raise ValueError(f"n_resamples must be a positive integer, got {n_resamples!r}")
    n_boot = int(n_resamples)
    if n_boot <= 0:
        raise ValueError(f"n_resamples must be a positive integer, got {n_boot}")

    # Written this way, NaN also fails the check.
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha}")

    # Build the Generator once, outside the chunk loop. An existing Generator is
    # returned unchanged, so its state advances across calls.
    rng = np.random.default_rng(seed)

    diffs = _bootstrap_differences(ctrl, trt, n_boot, rng)
    ci_lower, ci_upper = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])

    return BootstrapResult(
        difference=float(np.mean(trt) - np.mean(ctrl)),
        ci_lower=float(ci_lower),
        ci_upper=float(ci_upper),
        n_resamples=n_boot,
        alpha=float(alpha),
    )
