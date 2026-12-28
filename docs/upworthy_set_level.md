# Set-level checks on the Upworthy exploratory split

Amendment 2, change 6 of docs/ademp.md, with Amendments 3 to 5. Generated
by `scripts/run_set_level.py`; do not edit by hand.

## Set formation

Tests with no creation timestamp: 0

| Segment | Complete sets of 20 | Tests in dropped final set | Tests excluded |
|---|---|---|---|
| before | 17 | 3 | 0 |
| inside | 52 | 10 | 0 |
| after | 174 | 0 | 0 |

A test is excluded if any arm's expected count is below 5. A test with one
arm would have stopped the run, because it fails a dbt test.

## Share of sets flagged

Flagged sets / complete sets, with the Clopper-Pearson 95% interval. Under
random equal assignment, pooled dispersion still flags about 1% of sets and
the imbalance count about 0.59%, by chance.

| Segment | Pooled dispersion (primary) | Imbalance count (secondary) |
|---|---|---|
| before | 10/17 = 0.5882 (0.3292 to 0.8156) | 2/17 = 0.1176 (0.0146 to 0.3644) |
| inside | 52/52 = 1.0000 (0.9315 to 1.0000) | 52/52 = 1.0000 (0.9315 to 1.0000) |
| after | 9/174 = 0.0517 (0.0239 to 0.0959) | 2/174 = 0.0115 (0.0014 to 0.0409) |

These intervals assume that sets are independent. If bad sets cluster in
time, they are too narrow: in simulations where a fifth of sets were bad, in
runs of about 4, they contained the true share 62% to 67% of the time, not
95%. Longer runs are worse.

## Dispersion φ over complete sets

φ is close to 1 under random equal assignment. It is an estimate, not a
test. The 95% intervals come from 10,000 resamples of single sets,
and of runs of 4 consecutive sets as a sensitivity analysis.

| Segment | φ | Single sets | Runs of sets | Approximate (20 to 51 sets) |
|---|---|---|---|---|
| before | 1.6932 | not estimable | not estimable | not applicable |
| inside | 15.6035 | 13.4840 to 17.7790 | 12.5077 to 18.7475 | no |
| after | 8.8368 | 1.0474 to 24.5803 | 1.0480 to 24.5448 | no |

Intervals need at least 20 complete sets. The interval
from runs of sets was somewhat too narrow at every size checked: for
independent sets, it contained the true φ 87% of the time with 20 sets, 92%
with 52 and 93% with 95. Both intervals are
too narrow if bad sets cluster in time. Their widths are not evidence for or
against clustering.

## Reading the results

- The segment inside the window is a positive control, not evidence: the
  window was found by looking for imbalance.
- The segments before and after the window are not a fresh test. An earlier
  check of each test on its own had already flagged 18 of 3,823 tests there
  at p < 0.001, against about 4 expected by chance.
- Results for each set are in `upworthy_set_level_sets.csv`. No analysis
  of them was planned, so any pattern found there is exploratory.

Sets can be flagged by chance, so a flag on a single set can be a false
alarm. Compare the shares above with the nominal rates. When a set is
flagged, the checks report only this:

> Counts in this set vary more than independent, equal-probability assignment allows. Possible causes include clumped assignment, arm-specific loss and unequal intended shares. Counts alone cannot say which.

## Run details

- Git commit: 632052b3e1f0d507aff990ed02050564799cd89b
- Git tag: setlevel-frozen-2
- Raw file SHA-256: 8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce
- Master seed: 20261226
- Python: 3.12.16
- NumPy: 2.5.5
- SciPy: 1.18.1
- DuckDB: 2.0.1
- Tests read: 4,873
