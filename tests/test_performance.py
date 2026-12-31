"""Tests for analysis performance summaries in experimentguard.performance."""

import math

import pytest

from experimentguard.performance import Measure, summarize_analysis


def test_hand_example_four_rows():
    theta = 0.01
    estimate = [0.01, 0.05, 0.02, 0.00]
    standard_error = [0.01, 0.01, 0.01, 0.00]
    ci_lower = [-0.01, 0.03, 0.00, 0.00]
    ci_upper = [0.03, 0.07, 0.04, 0.00]
    p_value = [0.32, 0.001, 0.05, math.nan]

    result = summarize_analysis(
        theta=theta,
        estimate=estimate,
        standard_error=standard_error,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        p_value=p_value,
    )

    s = math.sqrt(0.0014 / 3)
    assert result.n_sim == 4
    assert result.n_nonfinite == 1

    assert result.bias.value == pytest.approx(0.01)
    assert result.bias.mcse == pytest.approx(s / 2)

    assert result.empirical_se.value == pytest.approx(s)
    assert result.empirical_se.mcse == pytest.approx(s / math.sqrt(6))

    assert result.coverage.value == pytest.approx(0.5)
    assert result.coverage.mcse == pytest.approx(0.25)

    assert result.rejection.value == pytest.approx(0.25)
    assert result.rejection.mcse == pytest.approx(math.sqrt(0.25 * 0.75 / 4))

    assert isinstance(result.bias, Measure)
    assert isinstance(result.empirical_se, Measure)
    assert isinstance(result.coverage, Measure)
    assert isinstance(result.rejection, Measure)


def test_zero_se_at_theta_zero_does_not_cover():
    result = summarize_analysis(
        theta=0.0,
        estimate=[0.0, 0.0],
        standard_error=[0.0, 0.01],
        ci_lower=[0.0, -0.02],
        ci_upper=[0.0, 0.02],
        p_value=[math.nan, 1.0],
    )

    assert result.n_sim == 2
    assert result.n_nonfinite == 1
    assert result.coverage.value == pytest.approx(0.5)
    assert result.rejection.value == pytest.approx(0.0)


def test_boundaries_inclusive_ci_and_strict_alpha():
    result = summarize_analysis(
        theta=0.02,
        estimate=[0.01, 0.03],
        standard_error=[0.01, 0.01],
        ci_lower=[0.00, 0.02],  # row 1 hits upper bound, row 2 hits lower bound
        ci_upper=[0.02, 0.04],
        p_value=[0.05, 0.05],
    )

    assert result.coverage.value == pytest.approx(1.0)
    assert result.coverage.mcse == pytest.approx(0.0)
    assert result.rejection.value == pytest.approx(0.0)
    assert result.rejection.mcse == pytest.approx(0.0)


def test_zero_se_and_nan_p_value_are_separate_rules():
    result = summarize_analysis(
        theta=0.0,
        estimate=[0.0, 0.0],
        standard_error=[0.0, 0.01],
        ci_lower=[-0.02, -0.02],
        ci_upper=[0.02, 0.02],
        p_value=[0.001, math.nan],
    )

    assert result.coverage.value == pytest.approx(0.5)
    assert result.rejection.value == pytest.approx(0.0)
    assert result.n_nonfinite == 2


def test_infinite_interval_counts_as_missing():
    result = summarize_analysis(
        theta=0.0,
        estimate=[0.0, 0.0],
        standard_error=[0.01, 0.01],
        ci_lower=[-math.inf, -0.02],
        ci_upper=[math.inf, 0.02],
        p_value=[0.5, 0.5],
    )

    assert result.coverage.value == pytest.approx(0.5)
    assert result.n_nonfinite == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        # unequal lengths
        {
            "theta": 0.0,
            "estimate": [0.0, 0.01],
            "standard_error": [0.01],
            "ci_lower": [-0.02, -0.01],
            "ci_upper": [0.02, 0.03],
            "p_value": [0.5, 0.5],
        },
        # fewer than 2 rows
        {
            "theta": 0.0,
            "estimate": [0.0],
            "standard_error": [0.01],
            "ci_lower": [-0.02],
            "ci_upper": [0.02],
            "p_value": [0.5],
        },
        # non-finite estimate
        {
            "theta": 0.0,
            "estimate": [0.0, math.nan],
            "standard_error": [0.01, 0.01],
            "ci_lower": [-0.02, -0.02],
            "ci_upper": [0.02, 0.02],
            "p_value": [0.5, 0.5],
        },
        # non-finite theta
        {
            "theta": math.nan,
            "estimate": [0.0, 0.01],
            "standard_error": [0.01, 0.01],
            "ci_lower": [-0.02, -0.02],
            "ci_upper": [0.02, 0.02],
            "p_value": [0.5, 0.5],
        },
    ],
)
def test_bad_input_raises_value_error(kwargs: dict):
    with pytest.raises(ValueError):
        summarize_analysis(**kwargs)
