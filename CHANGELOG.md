# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.1] - 2026-12-22

### Fixed
- `welch_ttest` now raises `ValueError` on NaN or infinite input instead of
  returning NaN.

### Added
- `simulate_binary_experiment` accepts `cluster_size` to assign whole clusters
  to an arm.
- `count_dispersion_test` checks a batch of two-arm experiments for clumped
  assignment and returns a `DispersionResult`.

### Changed
- **Breaking:** `simulate_binary_experiment` takes `n_per_arm` and assigns users
  to arms at random, replacing `n_control` and `n_treatment`.
- **Breaking:** `two_proportion_ztest` now uses the unpooled standard error by
  default, so its p-value and confidence interval agree. Pass `pooled=True`
  for the previous behaviour.
- **Breaking:** `ComparisonResult` now requires `alpha`, `se` and `pooled`, and
  rejects an unknown `method` or a pooled Welch result.
- `statsmodels` is now a development dependency only; installing the package no
  longer pulls it in.

## [0.1.0] - 2026-12-20

### Added
- GitHub Actions CI running ruff and pytest on Python 3.12 and 3.13.
- Ruff, pytest and pre-commit tooling.
- Smoke test for the package version.
- `two_proportion_ztest`: two-sided z-test for the difference between two proportions (pooled by default, unpooled Wald CI).
- `welch_ttest`: Welch's t-test for the difference between two means, returning the shared `ComparisonResult`.
- `proportion_lift`: absolute and relative uplift with confidence intervals, returning `LiftResult`.
- `bootstrap_diff_means`: percentile bootstrap interval for the difference in means, reproducible with a seed, returning `BootstrapResult`.
- `sample_size_two_proportions`: per-group sample size for a two-proportion test from a baseline rate and a relative minimum detectable effect.
- `simulate_binary_experiment` and `SimulatedExperiment`: seeded simulator for binary-outcome experiments with a known true relative lift, validated by a 10,000-run A/A test (rejection rate within 5% ± 2 Monte Carlo standard errors) and a power check against the sample-size calculator.

[Unreleased]: https://github.com/JosueFC/experiment-guard/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/JosueFC/experiment-guard/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/JosueFC/experiment-guard/releases/tag/v0.1.0
