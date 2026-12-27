# Set-level checks on the Upworthy exploratory split

Amendment 2, change 6 of docs/ademp.md, with Amendments 3 to 5. Generated
by `scripts/run_set_level.py`; do not edit by hand.

## Set formation

Tests with no creation timestamp: 2

| Segment | Complete sets of 20 | Tests in dropped final set | Tests excluded |
|---|---|---|---|
| before | 21 | 3 | 2 |
| inside | 53 | 4 | 0 |
| after | 3 | 19 | 1 |

A test is excluded if any arm's expected count is below 5. A test with one
arm would have stopped the run, because it fails a dbt test.

## Share of sets flagged

Flagged sets / complete sets, with the Clopper-Pearson 95% interval. Under
random equal assignment, pooled dispersion still flags about 1% of sets and
the imbalance count about 0.59%, by chance.

| Segment | Pooled dispersion (primary) | Imbalance count (secondary) |
|---|---|---|
| before | 3/21 = 0.1429 (0.0305 to 0.3634) | 0/21 = 0.0000 (0.0000 to 0.1611) |
| inside | 42/53 = 0.7925 (0.6589 to 0.8916) | 12/53 = 0.2264 (0.1228 to 0.3621) |
| after | 1/3 = 0.3333 (0.0084 to 0.9057) | 0/3 = 0.0000 (0.0000 to 0.7076) |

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
| before | 1.2595 | 1.1523 to 1.3684 | 1.1682 to 1.3419 | yes |
| inside | 1.9430 | 1.8304 to 2.0584 | 1.8398 to 2.0564 | no |
| after | 1.4765 | not estimable | not estimable | not applicable |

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
