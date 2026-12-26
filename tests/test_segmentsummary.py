"""Tests for the segment summary; synthetic records only."""

import math

import numpy as np
import pytest
from scipy.stats import binomtest

from experimentguard.segmentsummary import resample_indices, summarise_segment
from experimentguard.setformation import ExperimentRecord, SegmentSets


def make_set(counts):
    """Return one complete set: 20 tests that all have these arm counts."""
    return (ExperimentRecord("t", None, False, counts),) * 20


def summarise(sets, *, dropped=(), n_excluded=0, seed=1):
    segment = SegmentSets(
        sets=tuple(sets), dropped=tuple(dropped), n_excluded=n_excluded
    )
    return summarise_segment(
        segment,
        rng=np.random.default_rng(seed),
        run_rng=np.random.default_rng(seed + 1),
    )


def _assert_nan_pair(pair):
    assert len(pair) == 2
    assert math.isnan(pair[0])
    assert math.isnan(pair[1])


# --- Case 1: Identical sets --------------------------------------------------


def test_identical_sets_give_zero_width_phi_intervals():
    # (520, 480): X = (20^2 + 20^2) / 500 = 1.6 on 1 df, so p = 0.206 < 0.5.
    result = summarise([make_set((520, 480))] * 20)

    assert result.phi == pytest.approx(1.6)
    assert result.phi_ci == pytest.approx((1.6, 1.6))
    assert result.phi_run_ci == pytest.approx((1.6, 1.6))
    assert result.phi_ci_approximate is True

    # Per set, X = 32 on 20 df gives p = 0.043, so the pooled check stays quiet.
    assert result.pooled.n_flagged == 0
    assert result.pooled.ci == pytest.approx((0.0, 1 - 0.025 ** (1 / 20)))
    assert result.count.n_flagged == 20
    assert result.count.ci == pytest.approx((0.025 ** (1 / 20), 1.0))


# --- Case 2: Mixed df separates Sigma X / Sigma df from mean of set phis -----


def test_mixed_df_uses_sum_x_over_sum_df():
    # Set 1: 20 x (210, 190) -> X = 20, df = 20, phi = 1.0 (pooled p = 0.458).
    # Set 2: 20 x (120, 100, 80) -> X = 160, df = 40, phi = 4.0 (flagged).
    # Pooled phi = 180 / 60 = 3.0; unweighted mean of set phis would be 2.5.
    low_df = make_set((210, 190))
    high_df = make_set((120, 100, 80))

    result = summarise([low_df, high_df])
    expected_pooled_ci = binomtest(1, 2).proportion_ci(method="exact")

    assert result.n_sets == 2
    assert result.phi == pytest.approx(3.0)
    assert result.pooled.n_flagged == 1
    assert result.pooled.share == pytest.approx(0.5)
    assert result.pooled.ci == pytest.approx(
        (expected_pooled_ci.low, expected_pooled_ci.high)
    )
    assert result.count.n_flagged == 2
    assert result.count.share == pytest.approx(1.0)
    assert result.count.ci == pytest.approx((0.025 ** (1 / 2), 1.0))
    _assert_nan_pair(result.phi_ci)
    _assert_nan_pair(result.phi_run_ci)
    assert result.phi_ci_approximate is False


def test_resamples_pool_sum_x_over_sum_df_not_mean_set_phi():
    # 20 sets alternating in pairs: [L, L, H, H] * 5.
    # Every run of 4 has Sigma X = 360, Sigma df = 120 -> phi = 3.0 (not 2.5).
    # For iid resamples, k = 6 and k = 14 high-df sets give 31/13 and 59/17;
    # averaging set phis would instead give [1.9, 3.1].
    low_df = make_set((210, 190))
    high_df = make_set((120, 100, 80))
    sets = [low_df, low_df, high_df, high_df] * 5

    result = summarise(sets)

    assert result.phi == pytest.approx(3.0)
    assert result.phi_run_ci == pytest.approx((3.0, 3.0))
    assert result.phi_ci == pytest.approx((31 / 13, 59 / 17))
    assert result.phi_ci_approximate is True


# --- Case 3: Amendment 4 change 5 edges --------------------------------------


@pytest.mark.parametrize("n_sets", [0, 1, 19, 20, 51, 52])
def test_set_count_thresholds_for_phi_intervals(n_sets):
    result = summarise([make_set((520, 480))] * n_sets)

    assert result.n_sets == n_sets
    if n_sets == 0:
        assert math.isnan(result.phi)
        assert math.isnan(result.pooled.share)
        assert math.isnan(result.count.share)
        _assert_nan_pair(result.pooled.ci)
        _assert_nan_pair(result.count.ci)
        _assert_nan_pair(result.phi_ci)
        _assert_nan_pair(result.phi_run_ci)
        assert result.phi_ci_approximate is False
        return

    assert result.phi == pytest.approx(1.6)
    assert result.pooled.n_flagged == 0
    assert result.pooled.ci == pytest.approx((0.0, 1 - 0.025 ** (1 / n_sets)))
    assert result.count.n_flagged == n_sets
    assert result.count.ci == pytest.approx((0.025 ** (1 / n_sets), 1.0))

    if n_sets < 20:
        _assert_nan_pair(result.phi_ci)
        _assert_nan_pair(result.phi_run_ci)
        assert result.phi_ci_approximate is False
    else:
        assert result.phi_ci == pytest.approx((1.6, 1.6))
        assert result.phi_run_ci == pytest.approx((1.6, 1.6))
        assert result.phi_ci_approximate is (n_sets < 52)


# --- Case 4: Second interval uses consecutive sets of length 4 ---------------


def test_run_ci_uses_consecutive_sets():
    # (500, 500): phi = 0.0.  (550, 450): X = 10.0 on 1 df -> phi = 10.0.
    low = make_set((500, 500))
    high = make_set((550, 450))
    period_4 = [low, low, high, high] * 5
    clustered = [low] * 10 + [high] * 10

    res_p4 = summarise(period_4, seed=1)
    res_cl = summarise(clustered, seed=1)

    assert res_p4.phi == pytest.approx(5.0)
    assert res_cl.phi == pytest.approx(5.0)
    # iid resampling ignores order, so both give exact Binom(20, 0.5) [3, 7].
    assert res_p4.phi_ci == pytest.approx((3.0, 7.0))
    assert res_cl.phi_ci == pytest.approx((3.0, 7.0))
    # Every circular block of 4 in period_4 holds two 0s and two 10s -> [5, 5].
    assert res_p4.phi_run_ci == pytest.approx((5.0, 5.0))
    # Clustered runs of 4 keep 0s and 10s together, widening beyond iid width 4.
    assert res_cl.phi_run_ci[1] - res_cl.phi_run_ci[0] > (
        res_cl.phi_ci[1] - res_cl.phi_ci[0]
    )


def _reference_ci(statistics, dfs, *, run_length, seed):
    """Compute the phi interval one resample at a time, without the module."""
    n_sets = len(statistics)
    n_runs = math.ceil(n_sets / run_length)
    starts = np.random.default_rng(seed).integers(0, n_sets, size=(10_000, n_runs))
    phis = []
    for row in starts.tolist():
        drawn = [(start + step) % n_sets for start in row for step in range(run_length)]
        drawn = drawn[:n_sets]
        phis.append(sum(statistics[i] for i in drawn) / sum(dfs[i] for i in drawn))
    return tuple(np.quantile(phis, [0.025, 0.975], method="linear"))


def test_phi_intervals_match_a_direct_calculation():
    # 22 sets, all different, so any change to the run length, percentiles,
    # quantile method or generators moves an interval. 22 is not a multiple of 4.
    sets, statistics, dfs = [], [], []
    for d in range(22):
        if d % 3:
            # Per test: X = 2d^2 / 500 on 1 df.
            sets.append(make_set((500 + d, 500 - d)))
            statistics.append(20 * 2 * d**2 / 500)
            dfs.append(20)
        else:
            # Per test: X = 2d^2 / 100 on 2 df.
            sets.append(make_set((100 + d, 100, 100 - d)))
            statistics.append(20 * 2 * d**2 / 100)
            dfs.append(40)

    result = summarise(sets, seed=1)

    # summarise() gives the first interval seed 1 and the second seed 2.
    assert result.phi == pytest.approx(sum(statistics) / sum(dfs))
    assert result.phi_ci == pytest.approx(
        _reference_ci(statistics, dfs, run_length=1, seed=1)
    )
    assert result.phi_run_ci == pytest.approx(
        _reference_ci(statistics, dfs, run_length=4, seed=2)
    )


# --- Case 5: Dropped final set excluded from phi -----------------------------


def test_dropped_final_set_is_excluded_from_phi():
    complete = [make_set((500, 500))]
    dropped = make_set((550, 450))[:19]

    result = summarise(complete, dropped=dropped, n_excluded=3)

    assert result.n_sets == 1
    assert result.n_dropped == 19
    assert result.n_excluded == 3
    # Dropped tests are left out, so phi stays 0.0 (not 190 / 39 = 4.872).
    assert result.phi == pytest.approx(0.0)
    assert result.pooled.n_flagged == 0
    assert result.pooled.share == pytest.approx(0.0)
    assert result.pooled.ci == pytest.approx((0.0, 0.975))
    assert result.count.n_flagged == 0
    assert result.count.share == pytest.approx(0.0)
    assert result.count.ci == pytest.approx((0.0, 0.975))
    _assert_nan_pair(result.phi_ci)
    _assert_nan_pair(result.phi_run_ci)
    assert result.phi_ci_approximate is False


# --- Case 6: No complete sets reports NaN ------------------------------------


def test_no_complete_sets_reports_nan_never_zero():
    dropped = make_set((520, 480))[:19]

    result = summarise([], dropped=dropped, n_excluded=2)

    assert result.n_sets == 0
    assert result.n_dropped == 19
    assert result.n_excluded == 2
    assert result.pooled.n_flagged == 0
    assert result.count.n_flagged == 0
    assert math.isnan(result.pooled.share)
    assert math.isnan(result.count.share)
    assert math.isnan(result.phi)
    _assert_nan_pair(result.pooled.ci)
    _assert_nan_pair(result.count.ci)
    _assert_nan_pair(result.phi_ci)
    _assert_nan_pair(result.phi_run_ci)
    assert result.phi_ci_approximate is False


# --- resample_indices --------------------------------------------------------


def test_resample_indices_run_length_one_matches_direct_draws():
    actual = resample_indices(12, 50, 1, np.random.default_rng(7))
    expected = np.random.default_rng(7).integers(0, 12, size=(50, 12))

    assert actual.shape == (50, 12)
    np.testing.assert_array_equal(actual, expected)


def test_resample_indices_circular_runs_wrap_and_truncate():
    # n_sets = 6, run_length = 4 -> ceil(6 / 4) = 2 runs, trimmed from 8 to 6.
    indices = resample_indices(6, 200, 4, np.random.default_rng(1))

    assert indices.shape == (200, 6)
    assert np.all((indices >= 0) & (indices < 6))
    # Steps inside the first run (cols 0..3) and truncated second run (cols 4..5).
    np.testing.assert_array_equal((indices[:, 1:4] - indices[:, 0:3]) % 6, 1)
    np.testing.assert_array_equal((indices[:, 5:6] - indices[:, 4:5]) % 6, 1)
    # Confirm wrap-around from index 5 to 0 actually occurs.
    wrapped = ((indices[:, :3] == 5) & (indices[:, 1:4] == 0)).any() or (
        (indices[:, 4] == 5) & (indices[:, 5] == 0)
    ).any()
    assert wrapped


@pytest.mark.parametrize(
    ("n_sets", "n_resamples", "run_length"),
    [(0, 10, 4), (10, 0, 4), (10, 10, 0)],
)
def test_resample_indices_rejects_non_positive_arguments(
    n_sets, n_resamples, run_length
):
    with pytest.raises(ValueError):
        resample_indices(n_sets, n_resamples, run_length, np.random.default_rng(1))
