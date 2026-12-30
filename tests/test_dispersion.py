"""Tests for the batch count-dispersion check."""

import math

import numpy as np
import pytest

from experimentguard.dispersion import count_dispersion_test
from experimentguard.simulate import simulate_binary_experiment

# Every test here uses the deprecated function on purpose.
pytestmark = pytest.mark.filterwarnings("ignore:count_dispersion_test is deprecated")

TOL = 1e-10


def simulate_count_set(rng, *, cluster_size, size=20):
    experiments = [
        simulate_binary_experiment(
            baseline_rate=0.10,
            relative_lift=0.0,
            n_per_arm=1_000,
            cluster_size=cluster_size,
            seed=rng,
        )
        for _ in range(size)
    ]
    control = [e.total_control for e in experiments]
    treatment = [e.total_treatment for e in experiments]
    return control, treatment


def test_hand_case_three_experiments():
    # Signed SRM z-scores = (treatment - control) / sqrt(treatment + control):
    #   (50 - 50) / 10 =  0
    #   (60 - 40) / 10 = +2
    #   (40 - 60) / 10 = -2
    # mean = 0, sample variance (ddof=1) = (0 + 4 + 4) / 2 = 4.
    # statistic = (M - 1) * variance = 2 * 4 = 8, df = M - 1 = 2.
    # For chi-square(df=2), the upper-tail p-value is exp(-x / 2) = exp(-4),
    # which is ~0.0183: below 0.05, but not below 0.01.
    result = count_dispersion_test(
        control_counts=[50, 40, 60],
        treatment_counts=[50, 60, 40],
    )

    assert result.statistic == pytest.approx(8.0, abs=TOL, rel=0)
    assert result.df == 2
    assert result.p_value == pytest.approx(math.exp(-8 / 2), rel=1e-9, abs=0)
    assert result.flagged is False


def test_tiny_p_value_is_accurate():
    # Signed z-scores 0, +8 and -8: variance 64, statistic 128 and df 2, so
    # p = exp(-64), about 1.6e-28. Computing 1 - cdf would give 0.
    result = count_dispersion_test(
        control_counts=[50, 10, 90],
        treatment_counts=[50, 90, 10],
    )

    assert result.statistic == pytest.approx(128.0, rel=1e-12, abs=0)
    assert result.p_value == pytest.approx(math.exp(-64), rel=1e-9, abs=0)
    assert result.flagged is True


def test_steady_treatment_loss_is_not_flagged_as_clumping():
    # Twenty experiments that each lose the same treatment users: every z is
    # (40 - 60) / 10 = -2. Centring on the set's mean removes the shared shift,
    # so variance = 0, statistic = 0, df = 19 and p = 1. Without centring the
    # statistic would be 20 * 4 = 80. A steady loss is the SRM check's job.
    result = count_dispersion_test(
        control_counts=[60] * 20,
        treatment_counts=[40] * 20,
    )

    assert result.statistic == pytest.approx(0.0, abs=TOL, rel=0)
    assert result.df == 19
    assert result.p_value == pytest.approx(1.0, abs=TOL, rel=0)
    assert result.flagged is False


def test_clumped_assignment_is_flagged():
    # With cluster_size=10 and size=20 (df=19, DEFF=10), the chi-square cutoff
    # at alpha=0.01 is 36.19, giving P(flag) ~ 0.99995 on a single count set.
    rng = np.random.default_rng(42)
    control, treatment = simulate_count_set(rng, cluster_size=10)

    result = count_dispersion_test(control, treatment)

    assert result.flagged is True


def test_random_assignment_false_alarm_rate_within_2_mcse():
    # N = 4,000, alpha = 0.01 -> MCSE = sqrt(0.01 * 0.99 / 4_000) = 0.001573.
    # 1% +/- 2 MCSE = [0.006854, 0.013146] (28 to 52 flags).
    # A correct 1% test lands inside the band about 95.4% of the time.
    # Seed fixed once prior to running; deterministic regression guard. If it ever
    # fails, do not re-seed until it passes: run ~20 other seeds in a throwaway
    # script. About 19 in the band means the test is fine and this seed was the
    # unlucky 4.6%; many outside means a real bug.
    n_sets = 4_000
    alpha = 0.01
    mcse = math.sqrt(alpha * (1 - alpha) / n_sets)
    rng = np.random.default_rng(42)

    flags = 0
    for _ in range(n_sets):
        control, treatment = simulate_count_set(rng, cluster_size=1)
        result = count_dispersion_test(control, treatment, alpha=alpha)
        flags += result.flagged

    flag_rate = flags / n_sets
    assert flag_rate == pytest.approx(alpha, abs=2 * mcse, rel=0)


@pytest.mark.parametrize(
    ("control", "treatment", "alpha", "message"),
    [
        pytest.param([50], [50, 60, 40], 0.01, "length", id="different-lengths"),
        pytest.param([50], [50], 0.01, "at least 2", id="fewer-than-two"),
        pytest.param([-1, 50], [50, 50], 0.01, "non-negative", id="negative-count"),
        pytest.param([0, 50], [0, 50], 0.01, "positive", id="zero-total"),
        pytest.param(
            [50, 40],
            [50, 60],
            0.0,
            "alpha must be between 0 and 1",
            id="alpha-zero",
        ),
        pytest.param(
            [50, 40],
            [50, 60],
            1.0,
            "alpha must be between 0 and 1",
            id="alpha-one",
        ),
        pytest.param([float("nan"), 50], [50, 50], 0.01, "finite", id="nan-count"),
    ],
)
def test_invalid_input_raises(control, treatment, alpha, message):
    with pytest.raises(ValueError, match=message):
        count_dispersion_test(control, treatment, alpha=alpha)


def test_deprecation_warning_names_the_replacement():
    with pytest.warns(DeprecationWarning, match="pooled_dispersion_check") as record:
        count_dispersion_test([100, 101, 99], [100, 99, 101])

    # The warning points at the caller's line, not at the library.
    assert record[0].filename == __file__
