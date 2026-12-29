"""Tests for Bonferroni, Holm, and Benjamini-Hochberg p-value adjustments."""

import numpy as np
import pytest
from statsmodels.stats.multitest import multipletests

from experimentguard.multipletesting import adjust_pvalues

_METHOD_MAP = {
    "bonferroni": "bonferroni",
    "holm": "holm",
    "bh": "fdr_bh",
}


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_random_pvalues_match_statsmodels(method):
    rng = np.random.default_rng(42)
    # The fourth power gives many small p-values, so few adjusted ones are capped.
    p_values = rng.uniform(0.0, 1.0, size=50) ** 4

    actual = adjust_pvalues(p_values, method=method)
    expected = multipletests(p_values, method=_METHOD_MAP[method])[1]

    assert np.sum(expected < 1.0) >= 10
    np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_shuffled_order_preserves_adjusted_values_in_matching_order(method):
    rng = np.random.default_rng(7)
    p_values = np.array([0.001, 0.01, 0.02, 0.05, 0.12, 0.45, 0.90])
    perm = rng.permutation(len(p_values))

    original = adjust_pvalues(p_values, method=method)
    shuffled = adjust_pvalues(p_values[perm], method=method)

    np.testing.assert_allclose(shuffled, original[perm], rtol=1e-12, atol=1e-12)


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_tied_pvalues_receive_equal_adjusted_values(method):
    p_values = np.array([0.01, 0.04, 0.04, 0.04, 0.20, 0.20, 0.80])

    adjusted = adjust_pvalues(p_values, method=method)

    assert adjusted[1] == adjusted[2] == adjusted[3]
    assert adjusted[4] == adjusted[5]


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_single_pvalue_is_unchanged(method):
    actual = adjust_pvalues([0.037], method=method)

    np.testing.assert_allclose(actual, [0.037], rtol=0.0, atol=0.0)


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_large_pvalues_are_capped_at_one(method):
    p_values = [0.4, 0.6, 0.8, 0.95, 1.0]

    adjusted = adjust_pvalues(p_values, method=method)

    assert np.all(adjusted <= 1.0)
    assert np.all(adjusted >= 0.0)


@pytest.mark.parametrize(
    "bad_values",
    [
        pytest.param([], id="empty"),
        pytest.param([0.1, float("nan"), 0.5], id="nan"),
        pytest.param([0.1, float("inf"), 0.5], id="inf"),
        pytest.param([-0.01, 0.2], id="negative"),
        pytest.param([0.2, 1.01], id="above-one"),
    ],
)
def test_invalid_pvalues_raise_value_error(bad_values):
    with pytest.raises(ValueError):
        adjust_pvalues(bad_values, method="bh")


def test_invalid_method_raises_value_error():
    with pytest.raises(ValueError, match="method"):
        adjust_pvalues([0.01, 0.05], method="unknown")


@pytest.mark.parametrize(
    ("p_values", "method", "expected"),
    [
        ([0.01, 0.02, 0.03, 0.04], "bonferroni", [0.04, 0.08, 0.12, 0.16]),
        ([0.01, 0.02, 0.03, 0.04], "holm", [0.04, 0.06, 0.06, 0.06]),
        ([0.01, 0.02, 0.03, 0.04], "bh", [0.04, 0.04, 0.04, 0.04]),
        ([0.01, 0.04, 0.041], "holm", [0.03, 0.08, 0.08]),
        ([0.01, 0.04, 0.041], "bh", [0.03, 0.041, 0.041]),
    ],
)
def test_hand_calculated_examples(p_values, method, expected):
    assert adjust_pvalues(p_values, method=method) == pytest.approx(expected)


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_input_array_is_not_changed(method):
    p_values = np.array([0.30, 0.01, 0.20])

    adjust_pvalues(p_values, method=method)

    np.testing.assert_array_equal(p_values, [0.30, 0.01, 0.20])


@pytest.mark.parametrize("method", ["bonferroni", "holm", "bh"])
def test_two_dimensional_input_raises_value_error(method):
    with pytest.raises(ValueError, match="1-dimensional"):
        adjust_pvalues([[0.01, 0.02], [0.03, 0.04]], method=method)
