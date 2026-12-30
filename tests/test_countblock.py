"""Tests for vectorized count-only simulation helpers."""

import numpy as np
import pytest
from scipy.stats import chi2

from experimentguard.countblock import (
    assign_counts,
    clump_groups,
    set_decisions,
    simulate_statistics,
    srm_statistics,
)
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


# --- Clump grouping helper ---------------------------------------------------


@pytest.mark.parametrize(
    ("totals", "kwargs", "expected"),
    [
        pytest.param(
            np.array([2_345]),
            {"size": 10},
            (np.array([234]), np.array([10]), np.array([1]), np.array([5])),
            id="2345-size-10",
        ),
        pytest.param(
            np.array([2_345]),
            {"blocks": 1_000},
            (np.array([655]), np.array([2]), np.array([345]), np.array([3])),
            id="2345-into-1000-blocks",
        ),
        pytest.param(
            np.array([45]),
            {"blocks": 1_000},
            (np.array([955]), np.array([0]), np.array([45]), np.array([1])),
            id="45-into-1000-blocks",
        ),
        pytest.param(
            np.array([2_345, 2_345]),
            {"size": np.array([10, 1])},
            (
                np.array([234, 2_345]),
                np.array([10, 1]),
                np.array([1, 1]),
                np.array([5, 0]),
            ),
            id="mixed-sizes-per-test",
        ),
    ],
)
def test_clump_groups_hand_calculated(totals, kwargs, expected):
    actual = clump_groups(totals, **kwargs)

    assert len(actual) == 4
    for got, exp in zip(actual, expected, strict=True):
        assert got.shape == totals.shape
        np.testing.assert_array_equal(got, exp)


@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param({"size": 1}, id="size-1"),
        pytest.param({"size": 10}, id="size-10"),
        pytest.param({"size": 1_000}, id="size-1000"),
        pytest.param({"blocks": 1}, id="blocks-1"),
        pytest.param({"blocks": 10}, id="blocks-10"),
        pytest.param({"blocks": 1_000}, id="blocks-1000"),
    ],
)
def test_clump_groups_preserves_total_users(kwargs):
    # Include totals below 1,000, exact multiples, block boundaries, and a 2D
    # array alongside random sizes spanning small and large experiments.
    rng = np.random.default_rng(42)
    edge_totals = np.array(
        [1, 9, 10, 11, 45, 500, 999, 1_000, 1_001, 2_345, 10_000],
        dtype=int,
    )
    random_totals = rng.integers(1, 50_001, size=500)
    totals = np.concatenate([edge_totals, random_totals])

    for arr in (totals, np.array([[45, 999, 1_000], [1_001, 2_345, 10_000]])):
        n_a, s_a, n_b, s_b = clump_groups(arr, **kwargs)

        for part in (n_a, s_a, n_b, s_b):
            assert part.shape == arr.shape
            assert np.all(part >= 0)
        np.testing.assert_array_equal(n_a * s_a + n_b * s_b, arr)
        if "blocks" in kwargs:
            np.testing.assert_array_equal(n_a + n_b, kwargs["blocks"])
            np.testing.assert_array_equal(s_b - s_a, 1)
        else:
            assert np.all(s_b < kwargs["size"])


def test_clump_groups_preserves_total_with_mixed_size_array():
    rng = np.random.default_rng(42)
    totals = rng.integers(1, 50_001, size=(10, 20))
    sizes = rng.choice(np.array([1, 2, 5, 10, 50, 1_000]), size=totals.shape)

    n_a, s_a, n_b, s_b = clump_groups(totals, size=sizes)

    for part in (n_a, s_a, n_b, s_b):
        assert part.shape == totals.shape
        assert np.all(part >= 0)
    np.testing.assert_array_equal(n_a * s_a + n_b * s_b, totals)
    assert np.all(s_b < sizes)


@pytest.mark.parametrize(
    ("totals", "kwargs"),
    [
        pytest.param(np.array([2_345]), {}, id="neither-given"),
        pytest.param(np.array([2_345]), {"size": None, "blocks": None}, id="both-none"),
        pytest.param(
            np.array([2_345]), {"size": 10, "blocks": 1_000}, id="both-scalars"
        ),
        pytest.param(
            np.array([2_345, 2_345]),
            {"size": np.array([10, 1]), "blocks": 1_000},
            id="array-size-and-blocks",
        ),
    ],
)
def test_clump_groups_requires_exactly_one_mode(totals, kwargs):
    with pytest.raises(ValueError):
        clump_groups(totals, **kwargs)


# --- Random clump assignment -------------------------------------------------


@pytest.mark.parametrize(
    ("totals", "clump_kwargs", "shares"),
    [
        pytest.param(
            np.array([5, 10, 45, 500, 2_345, 10_000]),
            {"size": 10},
            np.array([0.5, 0.5]),
            id="equal-2arm-size-10",
        ),
        pytest.param(
            np.array([2_345, 2_345, 500, 12]),
            {"size": np.array([10, 1, 7, 20])},
            np.array([0.5, 0.5]),
            id="equal-2arm-mixed-size",
        ),
        pytest.param(
            np.array([45, 999, 1_000, 2_345, 10_000]),
            {"blocks": 1_000},
            np.full(5, 0.2),
            id="equal-5arm-blocks-1000",
        ),
        pytest.param(
            np.array([45, 1_000, 2_345, 2_500]),
            {"blocks": 1_000},
            np.array([1, 1.1]) / 2.1,
            id="unequal-2arm-blocks-1000",
        ),
    ],
)
def test_assign_counts_preserves_total_users(totals, clump_kwargs, shares):
    rng = np.random.default_rng(42)
    groups = clump_groups(totals, **clump_kwargs)

    counts = assign_counts(rng, groups, shares)

    assert counts.shape == (len(totals), len(shares))
    assert np.issubdtype(counts.dtype, np.integer)
    assert np.all(counts >= 0)
    np.testing.assert_array_equal(counts.sum(axis=1), totals)


@pytest.mark.parametrize(
    ("clump_size", "expected_var"),
    [
        pytest.param(1, 250.0, id="individual-var-250"),
        pytest.param(10, 2_500.0, id="clumps-of-10-var-2500"),
    ],
)
def test_assign_counts_clumping_inflates_variance(clump_size, expected_var):
    # N = 1,000, equal two-arm split:
    #   size = 1:  Var(X) = 1,000 * 0.5 * 0.5 = 250
    #   size = 10: 100 clumps of 10 -> Var(10 * C) = 10^2 * (100 * 0.5 * 0.5) = 2,500
    # Over 20,000 tests the sample variance RSE is ~sqrt(2 / 19,999) ~= 1%.
    rng = np.random.default_rng(42)
    totals = np.full(20_000, 1_000)
    groups = clump_groups(totals, size=clump_size)

    counts = assign_counts(rng, groups, np.array([0.5, 0.5]))

    assert np.var(counts[:, 0], ddof=1) == pytest.approx(expected_var, rel=0.05)


def test_assign_counts_respects_unequal_shares():
    # Mechanism 7 shares: 1 : 1.1 -> second arm receives 1.1 / 2.1 ~= 52.38%.
    # Using N = 2,500 with 1,000 blocks puts 1,000 users in group a (s_a = 2)
    # and 1,500 users in group b (s_b = 3), exercising shares on both groups.
    rng = np.random.default_rng(42)
    totals = np.full(2_000, 2_500)
    groups = clump_groups(totals, blocks=1_000)
    shares = np.array([1, 1.1]) / 2.1

    counts = assign_counts(rng, groups, shares)
    second_arm_share = float(np.mean(counts[:, 1] / totals))

    assert second_arm_share == pytest.approx(1.1 / 2.1, abs=0.003)


# --- Mechanisms --------------------------------------------------------------


@pytest.mark.parametrize(
    ("mechanism", "phi_two_arms", "phi_five_arms"),
    [
        pytest.param("none", 1, 1, id="none"),
        pytest.param("clumps_2", 2, 2, id="clumps-2"),
        pytest.param("clumps_10", 10, 10, id="clumps-10"),
        # Amendment 2, change 3: 10 tests with clumps of 2 and 10 ordinary.
        pytest.param("partial", 1.5, 1.5, id="partial"),
        # 500 blocks of 16 + 500 of 17: (500 * 16**2 + 500 * 17**2) / 16,500 = 545 / 33.
        pytest.param("time_blocks", 545 / 33, 545 / 33, id="time-blocks"),
        # One arm's share is (1 + r) times each other arm's, for k arms and N users:
        # phi = 1 + (N - 1) * (r / (k + r))**2.
        # Steady loss: r = -0.01, and N = 16,500 * (k - 0.01) / k after the loss.
        pytest.param("steady_loss", 1.4145, 1.0661, id="steady-loss"),
        # Unequal shares: r = 0.1 and N = 16,500.
        pytest.param("unequal_shares", 38.4127, 7.3433, id="unequal-shares"),
        # Amendment 2, change 3: 1 test with clumps of 10 and 19 ordinary.
        pytest.param("one_broken", 1.45, 1.45, id="one-broken"),
    ],
)
def test_mechanism_dispersion_matches_theory(mechanism, phi_two_arms, phi_five_arms):
    # For clumps, expected phi per test is (n_a * s_a**2 + n_b * s_b**2) / N, for any
    # number of arms.
    shape = (2_000, 20)

    for n_arms, phi in ((2, phi_two_arms), (5, phi_five_arms)):
        statistics = simulate_statistics(
            np.random.default_rng(42),
            mechanism,
            np.full(shape, n_arms),
            np.full(shape, 16_500),
        )

        assert statistics.mean() / (n_arms - 1) == pytest.approx(phi, rel=0.02)


def test_mixed_arms_and_totals_return_to_the_right_test():
    # With 1,000 blocks and totals that are multiples of 1,000, every block has
    # total / 1,000 users, so E[statistic] = (total / 1,000) * (k - 1).
    rng = np.random.default_rng(42)
    shape = (5_000, 20)
    arms = rng.choice([2, 3, 5], size=shape)
    totals = rng.choice([5_000, 20_000], size=shape)

    statistics = simulate_statistics(rng, "time_blocks", arms, totals)

    for k in (2, 3, 5):
        for total in (5_000, 20_000):
            cell = statistics[(arms == k) & (totals == total)]
            assert cell.mean() == pytest.approx(total / 1_000 * (k - 1), rel=0.05)
