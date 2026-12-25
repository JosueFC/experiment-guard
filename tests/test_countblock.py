"""Tests for vectorized count-only simulation helpers."""

import numpy as np
import pytest
from scipy.stats import chi2

from experimentguard.countblock import set_decisions, srm_statistics
from experimentguard.setlevel import imbalance_count_check, pooled_dispersion_check
from experimentguard.srm import srm_check

# Both atol and rtol are required: when expected == 0 (balanced row), a
# relative tolerance alone collapses to 0 and forbids any rounding noise.
ATOL = 1e-10
RTOL = 1e-9


# --- Per-test SRM statistics -------------------------------------------------


@pytest.mark.parametrize(
    "counts",
    [
        pytest.param(
            np.array(
                [
                    [5_200, 4_800],  # ordinary imbalance
                    [5_000, 5_000],  # balanced (expected chi2 = 0)
                    [0, 100],  # arm with zero users
                    [50_250, 49_750],  # tens of thousands
                    [30_000, 30_000],  # balanced in tens of thousands
                ]
            ),
            id="two-arm",
        ),
        pytest.param(
            np.array(
                [
                    [1_100, 1_000, 900, 1_050, 950],  # larger k (k = 5)
                    [0, 500, 500, 500, 500],  # arm with zero users
                    [20_000, 20_000, 20_000, 20_000, 20_000],  # balanced, large n
                    [10_000, 10_000, 10_000, 10_000, 10_001],  # non-divisible total
                ]
            ),
            id="five-arm",
        ),
        pytest.param(
            np.array(
                [
                    [333, 333, 334],  # non-divisible k = 3
                    [0, 15_000, 15_000],  # zero arm, large n
                    [10_000, 10_000, 10_000],  # balanced k = 3
                ]
            ),
            id="three-arm",
        ),
    ],
)
def test_srm_statistics_matches_srm_check(counts):
    expected = np.array([srm_check(row.tolist()).statistic for row in counts])

    actual = srm_statistics(counts)

    assert actual.shape == (counts.shape[0],)
    np.testing.assert_allclose(actual, expected, rtol=RTOL, atol=ATOL)


# --- Set-level decisions -----------------------------------------------------


def test_set_decisions_matches_setlevel_functions():
    # 200 sets of 20 tests with mixed k in 2..6, cycling through clump sizes
    # 1, 2 and 10. Clumps of 2 put some p-values near the 0.01 threshold, which
    # clumps of 10 overshoot. Totals are multiples of 10 in [1,000, 5,000], so
    # expected arm counts stay well above 5 for every test.
    rng = np.random.default_rng(42)
    n_sets = 200
    tests_per_set = 20
    experiment_sets: list[list[list[int]]] = []
    statistics = np.empty((n_sets, tests_per_set), dtype=float)
    df = np.empty((n_sets, tests_per_set), dtype=int)

    for i in range(n_sets):
        clump_size = (1, 2, 10)[i % 3]
        tests: list[list[int]] = []
        for j in range(tests_per_set):
            k = int(rng.integers(2, 7))
            total = int(rng.integers(100, 501)) * 10
            counts = rng.multinomial(total // clump_size, [1 / k] * k) * clump_size
            row = [int(c) for c in counts]
            tests.append(row)
            # Fill from scalar srm_check so this test stays independent of
            # srm_statistics.
            res = srm_check(row)
            statistics[i, j] = res.statistic
            df[i, j] = res.df
        experiment_sets.append(tests)

    expected_flagged = np.array(
        [pooled_dispersion_check(s).flagged for s in experiment_sets],
        dtype=bool,
    )
    expected_imbalanced = np.array(
        [imbalance_count_check(s).n_imbalanced for s in experiment_sets],
        dtype=int,
    )

    # Guard against vacuous passes (e.g., always returning False or a constant).
    assert expected_flagged.any()
    assert (~expected_flagged).any()
    assert (expected_imbalanced >= 16).any()
    assert (expected_imbalanced < 16).any()

    actual_flagged, actual_imbalanced = set_decisions(statistics, df)

    assert actual_flagged.shape == (n_sets,)
    assert actual_flagged.dtype == np.bool_
    assert actual_imbalanced.shape == (n_sets,)
    assert np.issubdtype(actual_imbalanced.dtype, np.integer)
    np.testing.assert_array_equal(actual_flagged, expected_flagged)
    np.testing.assert_array_equal(actual_imbalanced, expected_imbalanced)


@pytest.mark.parametrize(("p_value", "flagged"), [(0.0099, True), (0.0101, False)])
def test_pooled_threshold_is_one_percent(p_value, flagged):
    # Random sets rarely land this close to 0.01, so place the pooled p-value
    # on each side of it: 20 two-arm tests share the statistic equally (df = 20).
    statistics = np.full((1, 20), chi2.isf(p_value, 20) / 20)
    df = np.ones((1, 20), dtype=int)

    actual_flagged, _ = set_decisions(statistics, df)

    assert actual_flagged.tolist() == [flagged]


@pytest.mark.parametrize(("p_value", "n_imbalanced"), [(0.499, 20), (0.501, 0)])
def test_imbalanced_threshold_is_one_half(p_value, n_imbalanced):
    df = np.tile([1, 2, 3, 4], (1, 5))
    statistics = chi2.isf(p_value, df)

    _, actual_imbalanced = set_decisions(statistics, df)

    assert actual_imbalanced.tolist() == [n_imbalanced]
