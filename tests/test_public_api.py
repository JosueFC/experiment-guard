"""Tests pinning the public API exported from the package root."""

import experimentguard

EXPECTED_PUBLIC_API = (
    "BootstrapResult",
    "ComparisonResult",
    "DispersionResult",
    "LiftResult",
    "SRMResult",
    "SimulatedExperiment",
    "__version__",
    "bootstrap_diff_means",
    "count_dispersion_test",
    "proportion_lift",
    "sample_size_two_proportions",
    "simulate_binary_experiment",
    "srm_check",
    "two_proportion_ztest",
    "welch_ttest",
    "ImbalanceCountResult",
    "PooledDispersionResult",
    "eligible_tests",
    "imbalance_count_check",
    "pooled_dispersion_check",
    "PeekingCheckResult",
    "PeekingRate",
    "peeking_check",
    "peeking_false_positive_rate",
    "adjust_pvalues",
    "DuplicateAssignmentResult",
    "OrphanEventResult",
    "duplicate_assignment_check",
    "orphan_event_check",
    "DuplicateEventResult",
    "duplicate_event_check",
    "ConversionLog",
    "simulate_conversion_log",
)


def test_expected_names_resolve_on_package():
    missing = []
    for name in EXPECTED_PUBLIC_API:
        try:
            getattr(experimentguard, name)
        except AttributeError:
            missing.append(name)
    assert missing == [], f"Missing from experimentguard package root: {missing}"


def test_all_matches_expected_names():
    assert set(experimentguard.__all__) == set(EXPECTED_PUBLIC_API)


def test_all_is_sorted_without_duplicates():
    assert len(EXPECTED_PUBLIC_API) == len(set(EXPECTED_PUBLIC_API))
    public_names = experimentguard.__all__
    assert len(public_names) == len(set(public_names))
    assert list(public_names) == sorted(public_names)
