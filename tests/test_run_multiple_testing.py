"""Tests for the multiple-testing analysis; made-up numbers only."""

import numpy as np
import pytest
from scipy.stats import chi2_contingency
from scripts.run_multiple_testing import (
    click_pvalues,
    count_significant,
    is_eligible,
    shuffle_clicks,
)

# --- click_pvalues -----------------------------------------------------------


@pytest.mark.parametrize(
    ("impressions", "clicks"),
    [
        # A 10% click rate makes a missing no-click cell easy to see.
        pytest.param([1_000, 1_500], [100, 190], id="two-arms"),
        pytest.param([900, 1_000, 1_200, 1_500], [90, 120, 100, 170], id="four-arms"),
    ],
)
def test_pvalues_match_scipy_without_correction(impressions, clicks):
    table = [clicks, np.subtract(impressions, clicks)]
    expected = chi2_contingency(table, correction=False).pvalue

    actual = click_pvalues(impressions, [clicks])

    assert actual[0] == pytest.approx(expected, rel=1e-10)


def test_each_row_gets_its_own_pvalue():
    impressions = [1_000, 1_500]
    rows = [[100, 190], [130, 160], [120, 170]]

    together = click_pvalues(impressions, rows)
    one_by_one = [click_pvalues(impressions, [row])[0] for row in rows]

    np.testing.assert_allclose(together, one_by_one, rtol=1e-12)


def test_same_click_rate_in_every_arm_gives_one():
    assert click_pvalues([1_000, 3_000], [[10, 30]])[0] == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("impressions", "clicks"),
    [
        pytest.param([1_000], [[10]], id="one-arm"),
        pytest.param([1_000, 1_000], [10, 20], id="clicks-not-in-rows"),
        pytest.param([1_000, 1_000], [[10, 20, 30]], id="wrong-number-of-arms"),
        pytest.param([1_000, 0], [[10, 0]], id="empty-arm"),
        pytest.param([1_000, 10], [[10, 11]], id="more-clicks-than-impressions"),
    ],
)
def test_invalid_input_raises_value_error(impressions, clicks):
    with pytest.raises(ValueError):
        click_pvalues(impressions, clicks)


# --- is_eligible -------------------------------------------------------------


@pytest.mark.parametrize(
    ("clicks", "expected"),
    [
        pytest.param([5, 5], True, id="exactly-5"),
        pytest.param([5, 4], False, id="just-below"),
        pytest.param([0, 0], False, id="no-clicks"),
    ],
)
def test_eligibility_limit(clicks, expected):
    # 1,162 matters: dividing first gives slightly less than 5 here.
    assert is_eligible([1_162, 1_162], clicks) is expected


def test_eligibility_uses_expected_clicks_not_observed_ones():
    # 20 clicks over 1,000 and 3,000 impressions: 5 and 15 expected.
    assert is_eligible([1_000, 3_000], [0, 20]) is True
    # 19 clicks: only 4.75 expected in the smaller arm, although it has 10.
    assert is_eligible([1_000, 3_000], [10, 9]) is False


# --- shuffle_clicks ----------------------------------------------------------


def test_shuffle_keeps_the_total_and_never_exceeds_impressions():
    impressions = np.array([20, 40, 100])
    clicks = np.array([15, 30, 45])

    shuffled = shuffle_clicks(
        impressions, clicks, n_repeats=2_000, rng=np.random.default_rng(1)
    )

    assert shuffled.shape == (2_000, 3)
    assert np.all(shuffled.sum(axis=1) == 90)
    assert np.all((shuffled >= 0) & (shuffled <= impressions))


def test_shuffle_shares_clicks_in_proportion_to_impressions():
    # The observed split is reversed, so it must not influence the shuffle.
    shuffled = shuffle_clicks(
        [1_000, 3_000], [190, 10], n_repeats=5_000, rng=np.random.default_rng(2)
    )

    # SD of one draw is about 6 clicks, so 4 standard errors are about 0.35.
    assert shuffled[:, 1].mean() == pytest.approx(150, abs=0.35)


def test_shuffle_is_reproducible():
    first, second = (
        shuffle_clicks(
            [1_000, 3_000], [50, 150], n_repeats=20, rng=np.random.default_rng(3)
        )
        for _ in range(2)
    )
    np.testing.assert_array_equal(first, second)


def test_shuffled_clicks_give_about_five_percent_false_positives():
    impressions = [3_000, 3_500, 4_000, 3_500]
    shuffled = shuffle_clicks(
        impressions, [60, 40, 55, 45], n_repeats=20_000, rng=np.random.default_rng(4)
    )

    rate = np.mean(click_pvalues(impressions, shuffled) < 0.05)

    mcse = np.sqrt(0.05 * 0.95 / 20_000)
    assert abs(rate - 0.05) <= 4 * mcse


# --- count_significant -------------------------------------------------------


def test_counts_match_the_hand_worked_example():
    # Adjusted by hand: Bonferroni 0.04, 0.08, 0.12, 0.16; Holm 0.04, 0.06, 0.06,
    # 0.06; BH 0.04 four times.
    assert count_significant([0.01, 0.02, 0.03, 0.04]) == {
        "uncorrected": 4,
        "bonferroni": 1,
        "holm": 1,
        "bh": 4,
    }


def test_holm_can_find_more_than_bonferroni():
    # Bonferroni: 0.03, 0.06. Holm: 0.03, 0.03.
    assert count_significant([0.015, 0.030]) == {
        "uncorrected": 2,
        "bonferroni": 1,
        "holm": 2,
        "bh": 2,
    }


def test_alpha_is_used():
    assert count_significant([0.01, 0.02, 0.03, 0.04], alpha=0.025)["uncorrected"] == 2
