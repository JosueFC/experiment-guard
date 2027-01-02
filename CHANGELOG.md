# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `simulate_binary_experiment` accepts `rho`, the correlation of conversions within a
  cluster. With the default `rho=0`, seeded results are the same as in 0.2.0.
- `experimentguard.simulate.simulate_peeking_experiment`: an experiment analysed at
  several looks that stops at the first significant one.
- `experimentguard.performance`: performance measures and their Monte Carlo standard
  errors for the simulation study.

### Fixed
- The `adjust_pvalues` documentation now says a test is significant when its adjusted
  p-value is below alpha, matching the rest of the project.

## [0.2.0] - 2026-12-29

Nothing in this release breaks code written for 0.1.1, and seeded simulations give
the same results as before.

### Added
- `srm_check`: sample ratio mismatch for two or more arms, with equal or custom
  intended shares.
- `pooled_dispersion_check` and `imbalance_count_check`: look for assignment problems
  across a set of experiments. `eligible_tests` selects the experiments they can use.
- `peeking_check` flags more than one uncorrected look, based on the number of looks
  reported. `peeking_false_positive_rate` simulates how much repeated looks inflate
  false positives.
- `adjust_pvalues`: Bonferroni, Holm and Benjamini-Hochberg corrections.
- `duplicate_assignment_check`, `orphan_event_check` and `duplicate_event_check`: users
  in several arms, events from users who were never assigned, and events recorded more
  than once.
- `simulate_binary_experiment` accepts `treatment_loss`, which removes treatment users
  who did not convert.
- `simulate_conversion_log` lists the conversions of a simulated experiment, with
  optional double logging.

### Deprecated
- `count_dispersion_test` and `DispersionResult` will be removed in 1.0. Use
  `pooled_dispersion_check`, which accepts two or more arms. The old test can also flag
  a steady loss of users as clumping when experiment sizes vary.

### Notes
- The modules `countblock`, `setformation` and `segmentsummary` are internal to the
  Upworthy analysis. They may change or move without notice.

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

[Unreleased]: https://github.com/JosueFC/experiment-guard/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/JosueFC/experiment-guard/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/JosueFC/experiment-guard/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/JosueFC/experiment-guard/releases/tag/v0.1.0
