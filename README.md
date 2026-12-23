# ExperimentGuard

[![CI](https://github.com/JosueFC/experiment-guard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/JosueFC/experiment-guard/actions/workflows/ci.yml)

**Check whether an A/B test result can be trusted before you ship on it.**
ExperimentGuard is a Python library that analyses A/B test results and checks whether their conclusions can be trusted.

It is meant for analysts and data scientists to run in the gap between "the test finished" and "we're launching", when a significant p-value can still hide a broken experiment.

## What works today

- Two-proportion z-test (unpooled by default) and Welch's t-test
- Bootstrap interval for a difference in means
- Absolute and relative lift with confidence intervals
- Sample size for comparing two proportions
- A simulator for binary experiments, with random and clustered assignment
- A count-dispersion check for clumped assignment across a batch of two-arm experiments

## Planned

Checks for sample ratio mismatch, peeking, multiple testing, and duplicate or missing events.

## Evidence

The methods will be evaluated against three sources: a simulation study with known true effects ([pre-registered plan](docs/ademp.md)), a replication on the Upworthy Research Archive (32,487 real A/B tests with a documented randomization failure), and a simulated SaaS product that measures how much CUPED reduces variance.

**Status:** under active development. No study results are reported yet, and each finding will appear here only once a study produces it, with a link to the report.

## Development

```bash
uv sync
uv run pytest --cov
```
