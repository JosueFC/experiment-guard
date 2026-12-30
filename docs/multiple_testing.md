# Multiple testing on the Upworthy experiments

If 3,786 experiments are each tested at p < 0.05, about 5% can look significant by chance
alone. This page shows how many significant results survive three corrections, on the
exploratory split of the Upworthy Research Archive.

The rule below was fixed on 2026-12-28, before any p-value for clicks was computed
([devlog](../DEVLOG.md), Day 18). It is separate from the plan in [ademp.md](ademp.md).
The code is `scripts/run_multiple_testing.py`.

## The rule

- **One comparison is one experiment:** a Pearson chi-square test, without continuity
  correction, of whether the click rate is the same in all its arms.
- **The main result uses experiments outside the flagged window.** Experiments that
  failed the sample ratio check (p < 0.001), or with fewer than 5 expected clicks in an
  arm, are left out before testing.
- **Every experiment tested counts** in the corrections, not only the significant ones.
  All methods use the 0.05 level.

| Outside the window | Experiments |
|---|---|
| All | 3,823 |
| Failed the sample ratio check | 18 |
| Too few clicks | 19 |
| **Tested** | **3,786** |

## Clicks shuffled at random: no real differences

Each experiment's clicks were shared out at random among its arms, in proportion to
impressions, and the analysis was repeated 1,000 times (seed 20261229). Every significant
result here is false.

| | Result | MCSE |
|---|---|---|
| Significant without a correction, on average | 187.1 of 3,786 (4.94%) | 0.45 |
| Repeats with at least one false positive: Bonferroni | 4.1% | 0.6% |
| Repeats with at least one false positive: Holm | 4.1% | 0.6% |
| Repeats with at least one false positive: Benjamini-Hochberg | 4.3% | 0.6% |

## Real clicks

| Group | Tested | Uncorrected | Bonferroni | Holm | Benjamini-Hochberg |
|---|---|---|---|---|---|
| **Outside (main result)** | 3,786 | 1,682 (44.4%) | 362 (9.6%) | 367 (9.7%) | 1,292 (34.1%) |
| Outside, sample ratio failures kept in | 3,804 | 1,692 (44.5%) | 365 (9.6%) | 371 (9.8%) | 1,302 (34.2%) |
| Inside (illustration only) | 1,046 | 506 (48.4%) | 164 (15.7%) | 168 (16.1%) | 407 (38.9%) |

## What it means

- There were 1,682 significant experiments where chance alone gives about 187. Click
  rates differed between arms in many experiments.
- The corrections answer different questions. Bonferroni and Holm limit the chance of
  even one false positive. Benjamini-Hochberg limits the expected share of false
  positives among the significant results.
- Results that a correction removed were not shown to be false. Many are probably real
  differences that were too small for the stricter limit.

## Limits

- **Upworthy's editors watched results and decided when to stop.** This is
  [peeking](peeking.md). It adds false positives that no correction removes, and their
  number cannot be estimated from this data.
- The tests assume independent sessions, but one person may be counted twice.
- An arm is a package of headline, image and sometimes other text. A significant result
  does not show which package is best, or which part made the difference.
- Inside the window, most experiments failed the sample ratio check. Their higher share of
  significant results is not evidence of better packages.
