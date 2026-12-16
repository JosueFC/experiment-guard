# ExperimentGuard

[![CI](https://github.com/JosueFC/experiment-guard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/JosueFC/experiment-guard/actions/workflows/ci.yml)

**Check whether an A/B test result can be trusted before you ship on it.**
ExperimentGuard is a Python library that analyses experiment results and runs validity checks on them: sample ratio mismatch, correlated assignment, peeking, multiple testing, and duplicate or missing events.

It is meant for analysts and data scientists to run in the gap between "the test finished" and "we're launching", when a significant p-value can still hide a broken experiment.
The methods are being tested against three sources of evidence: in a simulation study with known true effects, in a replication on the Upworthy Research Archive (32,487 real A/B tests with a documented randomization failure), and on a simulated SaaS product that measures how much CUPED reduces variance.

**Status:** under active development. The two-proportion z-test is implemented and checked against statsmodels. No study results are reported yet, and each finding will appear here only once a study produces it, with a link to the report.
