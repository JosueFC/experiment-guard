"""Tests for peeking simulation and uncorrected-look check."""

import math

import numpy as np
import pytest

from experimentguard import two_proportion_ztest
from experimentguard.peeking import (
    _cumulative_counts,
    _two_proportion_pvalues,
    peeking_check,
    peeking_false_positive_rate,
)

# --- peeking_false_positive_rate ---------------------------------------------


def test_single_look_matches_nominal_alpha():
    result = peeking_false_positive_rate(
        baseline_rate=0.10,
        n_per_arm=20_000,
        n_looks=1,
        n_sim=20_000,
        alpha=0.05,
        seed=101,
    )

    target = 0.05
    mcse = math.sqrt(target * (1.0 - target) / 20_000)
    assert abs(result.false_positive_rate - target) <= 4 * mcse


@pytest.mark.parametrize(
    ("n_looks", "target"),
    [
        pytest.param(5, 0.1417, id="5-looks"),
        pytest.param(10, 0.1934, id="10-looks"),
        pytest.param(20, 0.2479, id="20-looks"),
    ],
)
def test_multiple_cumulative_looks_match_sequential_targets(n_looks, target):
    result = peeking_false_positive_rate(
        baseline_rate=0.10,
        n_per_arm=20_000,
        n_looks=n_looks,
        n_sim=20_000,
        alpha=0.05,
        seed=200 + n_looks,
    )

    mcse = math.sqrt(target * (1.0 - target) / 20_000)
    assert abs(result.false_positive_rate - target) <= 4 * mcse


@pytest.mark.parametrize(
    "counts",
    [(10, 100, 15, 100), (120, 1_000, 95, 1_000), (3, 40, 9, 61)],
)
def test_pvalues_match_the_library_z_test(counts):
    # At 3/40 vs 9/61, a pooled test would give 0.2705 instead of 0.2391.
    conv_a, n_a, conv_b, n_b = counts
    expected = two_proportion_ztest(
        successes_control=conv_a,
        total_control=n_a,
        successes_treatment=conv_b,
        total_treatment=n_b,
    ).p_value

    actual = _two_proportion_pvalues(*(np.array([[value]]) for value in counts))

    assert actual[0, 0] == pytest.approx(expected, rel=1e-12)


def test_counts_are_cumulative_with_random_arm_sizes():
    rng = np.random.default_rng(606)
    conv_a, n_a, conv_b, n_b = _cumulative_counts(0.10, 1_000, 4, 5_000, rng)

    # Look k comes after 2n * k / K users in total.
    expected_totals = np.tile([500, 1_000, 1_500, 2_000], (5_000, 1))
    np.testing.assert_array_equal(n_a + n_b, expected_totals)
    for counts in (conv_a, n_a, conv_b, n_b):
        assert np.all(np.diff(counts, axis=1) >= 0)
    # The final size of arm A is binomial(2,000, 0.5), with variance 500.
    assert n_a[:, -1].var(ddof=1) == pytest.approx(500, rel=0.1)


def test_alpha_and_mcse_are_used():
    result = peeking_false_positive_rate(
        baseline_rate=0.10,
        n_per_arm=20_000,
        n_looks=1,
        n_sim=20_000,
        alpha=0.01,
        seed=707,
    )
    rate = result.false_positive_rate

    assert abs(rate - 0.01) <= 4 * math.sqrt(0.01 * 0.99 / 20_000)
    assert result.mcse == pytest.approx(math.sqrt(rate * (1 - rate) / 20_000))


def test_empty_arm_gets_p_value_one():
    p_values = _two_proportion_pvalues(
        np.array([[0]]), np.array([[0]]), np.array([[1]]), np.array([[2]])
    )
    assert p_values[0, 0] == 1.0


def test_zero_conversions_are_not_flagged():
    p_values = _two_proportion_pvalues(
        np.array([[0, 0]]),
        np.array([[50, 100]]),
        np.array([[0, 0]]),
        np.array([[50, 100]]),
    )
    assert np.all(p_values == 1.0)

    result = peeking_false_positive_rate(
        baseline_rate=0.0,
        n_per_arm=100,
        n_looks=5,
        n_sim=200,
        alpha=0.05,
        seed=301,
    )
    assert result.false_positive_rate == 0.0


def test_same_seed_gives_same_result():
    kwargs = dict(
        baseline_rate=0.10,
        n_per_arm=2_000,
        n_looks=10,
        n_sim=500,
        alpha=0.05,
        seed=404,
    )
    assert peeking_false_positive_rate(**kwargs) == peeking_false_positive_rate(
        **kwargs
    )


def test_indivisible_total_users_raises_value_error():
    with pytest.raises(ValueError, match="divisible"):
        peeking_false_positive_rate(
            baseline_rate=0.10,
            n_per_arm=10,
            n_looks=3,
            n_sim=100,
            seed=505,
        )


# --- peeking_check -----------------------------------------------------------


def test_peeking_check_cases():
    assert peeking_check(1).flagged is False
    assert peeking_check(2, corrected=False).flagged is True
    assert peeking_check(5, corrected=True).flagged is False


def test_single_look_message_says_that_the_count_is_reported():
    # The check cannot know about looks that nobody reported.
    assert "reported look" in peeking_check(1).message


@pytest.mark.parametrize("bad_looks", [0, -1, 2.5, True, False])
def test_peeking_check_rejects_invalid_n_looks(bad_looks):
    with pytest.raises(ValueError):
        peeking_check(bad_looks)


@pytest.mark.parametrize("bad_corrected", ["yes", 1, None])
def test_peeking_check_rejects_non_bool_corrected(bad_corrected):
    with pytest.raises(ValueError, match="corrected"):
        peeking_check(3, corrected=bad_corrected)
