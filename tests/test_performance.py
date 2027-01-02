"""Tests for analysis performance summaries in experimentguard.performance."""

import math

import numpy as np
import pytest

from experimentguard.performance import (
    COVERAGE_Z,
    TYPE_I_Z,
    Measure,
    passes_pass_rule,
    peeking_role,
    srm_role,
    summarize_analysis,
    summarize_flags,
)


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


def test_summarize_flags_hand_rate():
    result = summarize_flags([False, True, False, False])

    assert result.value == pytest.approx(0.25)
    assert result.mcse == pytest.approx(math.sqrt(3 / 64))


@pytest.mark.parametrize(
    ("flagged", "expected_value"),
    [
        ([False, False, False], 0.0),
        ([True, True, True], 1.0),
    ],
)
def test_summarize_flags_extremes(flagged: list[bool], expected_value: float):
    result = summarize_flags(flagged)

    assert result.value == expected_value
    assert result.mcse == 0.0


def test_summarize_flags_accepts_numpy_bool_array():
    arr = np.array([True, False, False, False], dtype=bool)
    result = summarize_flags(arr)

    assert result.value == pytest.approx(0.25)
    assert result.mcse == pytest.approx(math.sqrt(3 / 64))


@pytest.mark.parametrize(
    "bad_input",
    [
        [],
        [True, None],
        [0.5, 1.0],
        np.array([[True, False], [False, True]], dtype=bool),
        np.array([], dtype=bool),
    ],
)
def test_summarize_flags_bad_input_raises_value_error(bad_input):
    with pytest.raises(ValueError):
        summarize_flags(bad_input)


@pytest.mark.parametrize(
    ("cluster_size", "treatment_loss", "expected_role"),
    [
        (1, 0.0, "false_alarm"),
        (1, 0.01, "detection"),
        (10, 0.0, "firing"),
        (10, 0.01, "firing"),
    ],
)
def test_srm_role_table(cluster_size: int, treatment_loss: float, expected_role: str):
    assert (
        srm_role(treatment_loss=treatment_loss, cluster_size=cluster_size)
        == expected_role
    )


@pytest.mark.parametrize(
    ("n_looks", "expected_role"),
    [
        (1, "false_alarm"),
        (5, "detection"),
        (20, "detection"),
    ],
)
def test_peeking_role_table(n_looks: int, expected_role: str):
    assert peeking_role(n_looks=n_looks) == expected_role


@pytest.mark.parametrize(
    ("n_hits", "nominal", "z", "expected"),
    [
        # Type I error (nominal=0.05, z=2.77) at n_sim=8,000
        (347, 0.05, TYPE_I_Z, True),
        (453, 0.05, TYPE_I_Z, True),
        (346, 0.05, TYPE_I_Z, False),
        (454, 0.05, TYPE_I_Z, False),
        # Coverage (nominal=0.95, z=3.11) at n_sim=8,000
        (7540, 0.95, COVERAGE_Z, True),
        (7660, 0.95, COVERAGE_Z, True),
        (7539, 0.95, COVERAGE_Z, False),
        (7661, 0.95, COVERAGE_Z, False),
    ],
)
def test_passes_pass_rule_exact_limits_at_8000(
    n_hits: int, nominal: float, z: float, expected: bool
):
    assert (
        passes_pass_rule(n_hits=n_hits, n_sim=8_000, nominal=nominal, z=z) is expected
    )


def test_n_no_interval_counts_each_cause():
    result = summarize_analysis(
        theta=0.01,
        estimate=[0.01, 0.01, 0.01, 0.01, 0.01],
        standard_error=[0.0, 0.01, 0.01, 0.01, 0.01],
        ci_lower=[0.0, math.nan, -0.01, -0.01, -0.01],
        ci_upper=[0.0, 0.03, math.inf, 0.03, 0.03],
        p_value=[math.nan, 0.5, 0.5, 0.5, 0.5],
    )

    assert result.n_sim == 5
    assert result.n_no_interval == 3
    assert result.n_nonfinite == 3
    assert result.coverage.value == pytest.approx(2 / 5)


def test_bad_p_value_alone_does_not_count_as_no_interval():
    result = summarize_analysis(
        theta=0.01,
        estimate=[0.01, 0.01],
        standard_error=[0.01, 0.01],
        ci_lower=[-0.01, -0.01],
        ci_upper=[0.03, 0.03],
        p_value=[math.nan, 0.5],
    )

    assert result.n_no_interval == 0
    assert result.n_nonfinite == 1
    assert result.coverage.value == pytest.approx(1.0)
