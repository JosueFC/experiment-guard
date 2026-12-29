# ExperimentGuard

[![CI](https://github.com/JosueFC/experiment-guard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/JosueFC/experiment-guard/actions/workflows/ci.yml)

**Check whether an A/B test result can be trusted before you ship on it.**

ExperimentGuard is a Python library for analysts and data scientists. It is meant for the gap between "the test finished" and "we're launching", when a significant p-value can still hide a broken experiment.

## Why it matters

This result looks ready to ship:

```python
from experimentguard import srm_check, two_proportion_ztest

result = two_proportion_ztest(
    successes_control=1_000,
    total_control=10_000,
    successes_treatment=1_100,
    total_treatment=9_500,
)
print(f"p-value: {result.p_value:.4f}")
# p-value: 0.0004

srm = srm_check([10_000, 9_500])
print(f"SRM p-value: {srm.p_value:.5f}, flagged: {srm.flagged}")
# SRM p-value: 0.00034, flagged: True
```

But if users were meant to be split 50/50, a gap of 500 users is very unlikely to be chance. Some users may have been lost or assigned wrongly, so the lift cannot be trusted until the cause is found.

## Install

ExperimentGuard is not on PyPI yet. Install it from GitHub (Python 3.12 or later):

```bash
pip install "git+https://github.com/JosueFC/experiment-guard"
```

## What works today

**Can I trust this experiment?**
- `srm_check`: sample ratio mismatch, for two or more arms
- `duplicate_assignment_check`: users who were assigned to more than one arm
- `orphan_event_check`: events from users who were never assigned
- `duplicate_event_check`: the same event recorded more than once
- `peeking_check`: flags more than one uncorrected look, based on the number of looks you report
- `pooled_dispersion_check` and `imbalance_count_check`: look for assignment problems across sets of 20 experiments
- `count_dispersion_test`: the same idea for a batch of two-arm experiments

**What does it say?**
- `two_proportion_ztest` (unpooled by default) and `welch_ttest`
- `proportion_lift`: absolute and relative lift with confidence intervals
- `bootstrap_diff_means`: bootstrap interval for a difference in means
- `adjust_pvalues`: Bonferroni, Holm and Benjamini-Hochberg corrections

**Planning and simulation**
- `sample_size_two_proportions`: sample size for a target effect
- `simulate_binary_experiment`: experiments with a known true effect, with optional clustered assignment or lost users
- `simulate_conversion_log`: a list of conversion ids, with optional double logging
- `peeking_false_positive_rate`: how much repeated looks inflate false positives

## Early results

These come from the exploratory part of the [Upworthy Research Archive](https://pmc.ncbi.nlm.nih.gov/articles/PMC8329003) (4,873 of 32,487 headline experiments), and from simulation. They are not final.

- **Known fault, clearly visible.** In the period that the archive's authors flagged for a randomization problem, 735 of 1,050 experiments (70.0%) failed the sample ratio check. Outside it, 18 of 3,823 (0.5%) failed, where chance alone would give about 4. [Report](docs/upworthy_exploratory.md)
- **Peeking is expensive.** Checking an A/A test 10 times and stopping at the first p < 0.05 gives a false positive 19.3% of the time, not 5%. [Devlog, Day 17](DEVLOG.md)

Whether the small excess outside the flagged period is real will be tested once, on data that has not been opened, with a [rule fixed in advance](docs/confirmatory_plan.md).

## Planned

- Variance reduction with CUPED
- The full simulation study ([pre-registered plan](docs/ademp.md))
- The confirmatory Upworthy run
- A Streamlit demo and a PyPI release

## Limits

- The checks can show that something is wrong with an experiment, but not always what. Counts alone cannot tell clumped assignment, lost users and unequal intended shares apart.
- Passing every check does not prove that an experiment is valid.
- `peeking_check` cannot find looks that nobody reported.

## Development

```bash
uv sync
uv run pytest --cov
```

The [devlog](DEVLOG.md) records each decision, prediction and mistake along the way.
