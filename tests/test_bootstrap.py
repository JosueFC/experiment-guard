"""Tests for the percentile bootstrap difference-in-means interval."""

import dataclasses
import math

import numpy as np
import pytest
from scipy.stats import t

from experimentguard import bootstrap as bootstrap_module
from experimentguard.bootstrap import BootstrapResult, bootstrap_diff_means
from experimentguard.means import welch_ttest

# Contract for src/experimentguard/bootstrap.py:
#   _CHUNK_ELEMENTS: int
#       Module-level budget of elements per (chunk, n) buffer. Read at call
#       time (not bound as a default argument) so tests can monkeypatch it.
#       chunk_size = max(1, _CHUNK_ELEMENTS // max(n_control, n_treatment)).
#
#   _bootstrap_differences(
#       control: np.ndarray,
#       treatment: np.ndarray,
#       n_resamples: int,
#       rng: np.random.Generator,
#   ) -> np.ndarray
#       Shape (n_resamples,): mean(treatment*) - mean(control*) per resample.
#
#   bootstrap_diff_means(
#       control: ArrayLike,
#       treatment: ArrayLike,
#       *,
#       n_resamples: int = 10_000,
#       alpha: float = 0.05,
#       seed: int | np.random.Generator | None = None,
#   ) -> BootstrapResult
#
#   BootstrapResult fields (frozen=True, slots=True):
#       difference: float   # mean(treatment) - mean(control), observed data
#       ci_lower: float
#       ci_upper: float
#       n_resamples: int
#       alpha: float
#
#   Seeding: passing an int builds a fresh Generator (identical calls repeat);
#   passing a Generator uses it directly and advances its state.
#   A fixed seed is reproducible for a given chunk size and draw order. Those
#   are implementation details: tests check self-consistency, not golden values.

TOL = 1e-10


def _sample_pair(seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    return rng.normal(loc=50, scale=10, size=60), rng.normal(loc=54, scale=12, size=60)


# --- Seeding behavior --------------------------------------------------------


def test_same_int_seed_gives_identical_bounds():
    control, treatment = _sample_pair()

    first = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=42)
    second = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=42)

    assert isinstance(first, BootstrapResult)
    assert dataclasses.is_dataclass(first)
    assert first == second
    assert first.n_resamples == 1_000
    assert first.alpha == 0.05


def test_fresh_generators_with_same_seed_give_identical_bounds():
    control, treatment = _sample_pair()

    first = bootstrap_diff_means(
        control, treatment, n_resamples=1_000, seed=np.random.default_rng(42)
    )
    second = bootstrap_diff_means(
        control, treatment, n_resamples=1_000, seed=np.random.default_rng(42)
    )

    assert first == second


def test_different_seeds_give_different_bounds():
    control, treatment = _sample_pair()

    first = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=42)
    second = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=43)

    assert first.difference == second.difference
    assert (first.ci_lower, first.ci_upper) != (second.ci_lower, second.ci_upper)


def test_reusing_generator_advances_stream():
    # Guards against copying/resetting an existing Generator inside the function,
    # which would silently correlate resamples across a simulation loop.
    control, treatment = _sample_pair()
    rng = np.random.default_rng(42)

    first = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=rng)
    second = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=rng)

    assert first.difference == second.difference
    assert (first.ci_lower, first.ci_upper) != (second.ci_lower, second.ci_upper)


# --- Sanity check against Welch's t-test -------------------------------------


@pytest.mark.parametrize("chunk_elements", [None, 20_000])
def test_matches_welch_on_normal_data(monkeypatch, chunk_elements):
    # chunk_elements=None uses the default budget (one chunk at this size).
    # 20_000 // 500 = 40 resamples per chunk, so the multi-chunk path is used.
    #
    # At B=10_000, quantile MCSE is ~0.0267 * SE; plus a few thousandths of an
    # SE of systematic gap between bootstrap (1/n, normal quantile) and Welch
    # (1/(n-1), t with df ~870). 0.15 * welch_se is ~5.6 MCSE.
    if chunk_elements is not None:
        monkeypatch.setattr(bootstrap_module, "_CHUNK_ELEMENTS", chunk_elements)

    rng = np.random.default_rng(123)
    control = rng.normal(loc=50, scale=10, size=500)
    treatment = rng.normal(loc=53, scale=15, size=500)
    alpha = 0.05

    welch = welch_ttest(control, treatment, alpha=alpha)
    boot = bootstrap_diff_means(
        control, treatment, n_resamples=10_000, alpha=alpha, seed=42
    )

    t_crit = float(t.ppf(1 - alpha / 2, df=welch.df))
    welch_se = (welch.ci_upper - welch.ci_lower) / (2 * t_crit)
    tol = 0.15 * welch_se

    assert boot.difference == pytest.approx(welch.difference, abs=TOL, rel=0)
    assert boot.ci_lower == pytest.approx(welch.ci_lower, abs=tol, rel=0)
    assert boot.ci_upper == pytest.approx(welch.ci_upper, abs=tol, rel=0)


# --- alpha ---------------------------------------------------------------------


def test_smaller_alpha_gives_wider_nested_interval():
    # Same seed means the same resamples, so the 99% interval is built from the
    # same sorted draws as the 90% one. Using alpha where alpha / 2 is meant
    # (or the reverse) would break the nesting or the ordering.
    control, treatment = _sample_pair()

    narrow = bootstrap_diff_means(
        control, treatment, n_resamples=2_000, alpha=0.10, seed=42
    )
    wide = bootstrap_diff_means(
        control, treatment, n_resamples=2_000, alpha=0.01, seed=42
    )

    assert wide.alpha == 0.01
    assert narrow.alpha == 0.10
    assert wide.ci_lower < narrow.ci_lower
    assert narrow.ci_upper < wide.ci_upper


# --- Chunking ----------------------------------------------------------------


@pytest.mark.parametrize("n_resamples", [1, 7, 10, 11, 100])
def test_every_resample_is_filled_across_chunk_boundaries(monkeypatch, n_resamples):
    # Constant arms make every resample's difference exactly 29.99 - 19.99, so
    # an entry that was never written (0.0 or garbage) cannot pass as a draw.
    # Different arm sizes check that the chunk size follows the larger arm:
    # 600 // 60 = 10 resamples per chunk, so B = 7 is under one chunk, B = 10
    # is exactly one, B = 11 leaves a short last chunk, B = 100 is ten chunks.
    monkeypatch.setattr(bootstrap_module, "_CHUNK_ELEMENTS", 600)
    control = np.full(60, 19.99)
    treatment = np.full(40, 29.99)

    draws = bootstrap_module._bootstrap_differences(
        control, treatment, n_resamples, np.random.default_rng(0)
    )

    assert draws.shape == (n_resamples,)
    assert np.allclose(draws, 10.0, atol=TOL, rtol=0)


def test_chunk_budget_smaller_than_one_row_still_runs(monkeypatch):
    # chunk_size must never reach 0, or the loop would never advance.
    monkeypatch.setattr(bootstrap_module, "_CHUNK_ELEMENTS", 1)
    control, treatment = _sample_pair()

    draws = bootstrap_module._bootstrap_differences(
        control, treatment, 25, np.random.default_rng(0)
    )

    assert draws.shape == (25,)
    assert np.all(np.isfinite(draws))


# --- Degenerate case ---------------------------------------------------------


def test_constant_arrays_give_zero_width_interval():
    control = np.full(50, 19.99)
    treatment = np.full(50, 29.99)

    result = bootstrap_diff_means(control, treatment, n_resamples=1_000, seed=42)

    assert result.difference == pytest.approx(10.0, abs=TOL, rel=0)
    assert result.ci_lower == result.ci_upper
    assert result.ci_lower == pytest.approx(result.difference, abs=TOL, rel=0)


# --- Invalid input -----------------------------------------------------------


@pytest.mark.parametrize("arm", ["control", "treatment"])
@pytest.mark.parametrize("bad", [[], [1.0]])
def test_empty_or_single_element_sample_raises(arm, bad):
    valid = [1.0, 2.0, 3.0]
    kwargs = {"control": valid, "treatment": valid, arm: bad}
    with pytest.raises(
        ValueError, match=rf"{arm} must contain at least 2 observations"
    ):
        bootstrap_diff_means(**kwargs, n_resamples=100, seed=0)


@pytest.mark.parametrize("arm", ["control", "treatment"])
@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf])
def test_non_finite_sample_raises(arm, bad_val):
    valid = [1.0, 2.0, 3.0]
    kwargs = {"control": valid, "treatment": valid, arm: [1.0, bad_val, 3.0]}
    with pytest.raises(ValueError, match=rf"{arm} must contain only finite values"):
        bootstrap_diff_means(**kwargs, n_resamples=100, seed=0)


@pytest.mark.parametrize("bad", [0, -10, 100.5, 100.0, "100", True, None])
def test_invalid_n_resamples_raises(bad):
    control, treatment = _sample_pair()
    with pytest.raises(ValueError, match=r"n_resamples must be a positive integer"):
        bootstrap_diff_means(control, treatment, n_resamples=bad, seed=0)


@pytest.mark.parametrize("alpha", [0, 1, -0.05, 1.5, math.nan])
def test_alpha_outside_unit_interval_raises(alpha):
    control, treatment = _sample_pair()
    with pytest.raises(ValueError, match=r"alpha must be between 0 and 1"):
        bootstrap_diff_means(control, treatment, n_resamples=100, alpha=alpha, seed=0)
