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

## What it has found so far

1. **It flags a known failure.** The authors of the [Upworthy Research Archive](https://pmc.ncbi.nlm.nih.gov/articles/PMC8329003) later [identified a period](https://pmc.ncbi.nlm.nih.gov/articles/PMC11239857/) in which randomization probably failed. `pooled_dispersion_check` flagged all 52 sets of 20 experiments from that period. This shows that the check works, not that it discovered the problem. It also flagged 10 of 17 sets before the period and 9 of 174 after it, where chance gives about 1%. That excess is still to be confirmed on new data. [Report](docs/upworthy_exploratory.md)
2. **Uncorrected p-values mislead at scale.** Outside that period, 1,682 of 3,786 experiments had p < 0.05 for a difference in click rate. Chance alone gives about 187. Bonferroni kept 362 and Benjamini-Hochberg 1,292. [Report](docs/multiple_testing.md)
3. **Peeking is expensive.** Checking an A/A test 10 times and stopping at the first p < 0.05 gives a false positive 19.3% of the time, not 5%. [Report](docs/peeking.md)

**How it was done.** The simulation study and the main Upworthy checks follow a [written plan](docs/ademp.md) with fourteen dated amendments, a [second plan](docs/ademp2.md) covers the other methods, and exploratory results are labelled as such. AI models audited the code three times, and the [audits](docs/audits) are public. The confirmatory Upworthy data has not been opened, and its [decision rule](docs/confirmatory_plan.md) is already fixed.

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
- `pooled_dispersion_check`: looks for assignment problems across many experiments
- `imbalance_count_check`: the same idea for a set of exactly 20 experiments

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

## Planned

- Variance reduction with CUPED
- The full simulation study ([plan](docs/ademp.md))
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
