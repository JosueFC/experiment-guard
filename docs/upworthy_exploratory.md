# What the Upworthy exploratory split shows

This page interprets the results in [upworthy_set_level.md](upworthy_set_level.md),
which the frozen run generated on 2026-12-27. The plan is in [ademp.md](ademp.md).
Sections 1 and 2 report planned results. Section 3 repeats an earlier check.
Sections 4 and 5 were not planned, so they are exploratory.

Outside the window, the primary check (pooled dispersion) flagged more sets than
the 1% expected by chance: 10 of 17 before it (58.8%) and 9 of 174 after it
(5.2%). The secondary check (imbalance count) was above chance before the window
(2 of 17, 11.8%) and compatible with chance after it (2 of 174, 1.1%). Most of
the φ of 8.84 after the window comes from one extreme set, set 26; without it, φ
is 1.07 (exploratory). Counts alone cannot tell clumped assignment, arm-specific
loss and unequal intended shares apart. Whether the excess replicates is a
question for the confirmatory split, which has not been opened.

## 1. Planned results outside the window

A set is 20 tests in a row by creation time. By chance, pooled dispersion flags
about 1% of sets and the imbalance count about 0.59%.

| Segment | Sets | Pooled dispersion (primary) | Imbalance count (secondary) | φ (95% interval) |
|---|---|---|---|---|
| before | 17 | 10 = 58.8% (32.9% to 81.6%) | 2 = 11.8% (1.5% to 36.4%) | 1.69 (not estimable) |
| after | 174 | 9 = 5.2% (2.4% to 9.6%) | 2 = 1.1% (0.1% to 4.1%) | 8.84 (1.05 to 24.58) |

Before the window, neither the primary interval (32.9% to 81.6%) nor the
secondary interval (1.5% to 36.4%) includes its chance rate (1% or 0.59%). After
the window, the primary interval (2.4% to 9.6%) lies above 1%, while the
secondary interval (0.1% to 4.1%) includes 0.59%. The `before` segment has no φ
interval because Amendment 4 requires at least 20 complete sets to compute
either bootstrap interval (with fewer sets, the intervals are too narrow), and
`before` has only 17. All three interval types—Clopper–Pearson, the single-set
φ bootstrap, and the run-of-4 φ bootstrap—can be too narrow if bad sets cluster
in time across neighbouring sets: in Amendment 4's synthetic checks with bad
sets in runs of about 4, Clopper–Pearson covered the true share 62% to 67% of
the time, the single-set bootstrap 58% to 64%, and the run-of-4 bootstrap 73%
to 83%, instead of 95% (longer runs reduce coverage further). Even when sets are
independent, the run-of-4 sensitivity interval fell somewhat below 95% coverage
in Amendment 5's checks (87% at 20 sets and 92% to 93% at 52 to 95 sets), so a
lower bound near 1 like `after`'s 1.05 should be read cautiously.

When a set is flagged, the checks report only this:

> Counts in this set vary more than independent, equal-probability assignment allows. Possible causes include clumped assignment, arm-specific loss and unequal intended shares. Counts alone cannot say which.

## 2. Positive control: inside the window

| Segment | Sets | Pooled dispersion | Imbalance count | φ (95% interval) |
|---|---|---|---|---|
| inside | 52 | 52 = 100% (93.2% to 100%) | 52 = 100% (93.2% to 100%) | 15.60 (13.48 to 17.78) |

Both checks flagged all 52 complete sets inside the window, and pooled φ
reached 15.60 (95% interval 13.48 to 17.78), far above 1. That shows the
pipeline and both set-level checks work on real archive data and catch severe
excess dispersion when it is present. It is not independent evidence that the
window itself is bad, because the archive authors likely picked those dates by
looking for imbalanced tests across the archive, which builds high imbalance
inside the window by construction.

## 3. The earlier check of single tests

On Day 14, a sample ratio mismatch check ran on each test alone (p < 0.001).

| Tests | Flagged | Expected by chance |
|---|---|---|
| Inside the window: 1,050 | 735 (70.0%) | about 1 |
| Outside the window: 3,823 | 18 (0.5%) | about 4 |

This agrees in direction with section 1: the Day 14 check had already found 18
of 3,823 outside-window tests at p < 0.001, roughly 4.7 times the ~3.8 expected
by chance. Because it ran on the same 3,823 exploratory tests, it is not
independent evidence. Before the set-level run, we had already seen those 18
single-test flags (along with the split's test counts and the authors' note
about the cache issue), but not how tests grouped into sets, how the outside
tests split between `before` and `after`, or the resulting φ estimates.

## 4. Exploratory: could unequal arm shares explain the excess?

Suppose that in every test, one arm was meant to get (1 + r) times the share of
each other arm. `scripts/allocation_sensitivity.py` finds the r that gives the
observed φ, then predicts how many sets each check would flag.

| Segment | φ | r | Pooled: predicted | Pooled: observed | Count: predicted | Count: observed |
|---|---|---|---|---|---|---|
| before | 1.69 | 3.05% | 84.7% | 58.8% | 41.2% | 11.8% |
| after | 8.84 | 10.41% | 100.0% | 5.2% | 100.0% | 1.1% |
| after without set 26 | 1.07 | 0.95% | 3.0% | 4.6% | 1.3% | 1.2% |

Only `after without set 26` fits the predictions closely, with `r = 0.95%`
predicting 3.0% pooled and 1.3% count flags against observed shares of 4.6% and
1.2%. Neither full segment fits: in `after`, a uniform `r = 10.41%` predicts
100.0% flagged on both checks rather than the observed 5.2% and 1.1%, and in
`before`, a uniform `r = 3.05%` predicts 84.7% pooled and 41.2% count flags—both
above the upper bounds of `before`'s observed 95% intervals (32.9% to 81.6%, and
1.5% to 36.4%). What this rules out is specifically the **same** relative excess
`r` applied to every test in a segment, not unequal intended shares altogether:
a mix where most tests are balanced and a subset carry larger share tilts (or
where `r` varies across tests) could still raise φ without matching these
predictions. Two limits apply to this comparison: it assumes a single constant
`r` across all tests, and it uses test sizes from `upworthy_test_sizes.csv`
across the whole exploratory split rather than each segment's own mix of arm
counts and impression totals. Within those limits, a persistent tilt around 1%
remains hard to rule out for `after without set 26`, whereas `after` as a whole
does not match a uniform ~10% tilt, and `before`'s lower flag rates—especially
on the count check—point away from a uniform ~3% tilt as well.

## 5. Exploratory: patterns noticed afterwards

These patterns were found by looking at the saved rows, so they are ideas to
check on new data, not findings.

**One extreme set.** Set 26 after the window (2014-04-11 to 2014-04-15) has
φ = 1,228 and holds 88% of the segment's total chi-square. Without it, φ for the
segment falls from 8.84 to 1.07.

**A small excess in many sets.** By chance, slightly fewer than half of the sets
should have φ above 1.

| Segment | Sets | φ above 1 | Expected by chance | Median φ |
|---|---|---|---|---|
| before | 17 | 17 | about 8 | 1.57 |
| after | 174 | 115 | about 83 | 1.07 |

Although set 26 carries φ = 1,228 and 88% of `after`'s total chi-square, only
11 of its 20 tests have p < 0.5—barely above the 10 expected by chance (about a
41% probability of seeing 11 or more under independent equal assignment). That
suggests the spike is likely driven by one or a small handful of severely
imbalanced tests rather than a moderate imbalance hitting most tests in the set.
Still, set 26 alone does not explain the excess in `after`. Removing it leaves 8
of 173 sets (4.6%) flagged by pooled dispersion (against ~1.7 expected by
chance), φ at 1.07 instead of 1.00, and 114 of the remaining 173 sets (65.9%)
above φ = 1, well past the ~83 expected by chance. The `before` segment
looks quite different from `after`: rather than one extreme spike over a mild
background, the excess is larger and appears in every set, with all
17 of 17 sets above φ = 1 (versus about 8 expected), a median φ of 1.57
(compared with 1.07 in `after`), and much higher flagged shares on both checks
(58.8% pooled and 11.8% count, versus 4.6% and 1.2% in `after` without set 26).
This does not mean that every test was affected: a few imbalanced tests in each
set could give the same pattern.

## 6. Limits and open questions

- **What counts alone cannot tell apart:** Without shared arm labels or
  assignment logs, excess dispersion cannot distinguish clumped assignment from
  arm-specific user loss or unequal intended arm shares; it indicates only that
  counts vary more than independent, equal-probability assignment allows.
- **Archive-wide window selection (Amendment 2):** The authors probably chose
  2013-06-25 through 2014-01-10 by inspecting imbalanced tests across the whole
  archive, including the unopened confirmatory split. That turns the
  inside-window segment into a positive control rather than evidence. If the
  dates miss the true start or end of the problem, some affected tests would
  also fall just outside the window.
- **Possible dependence across sets:** A fault lasting days or weeks affects
  neighbouring sets together, which makes Clopper–Pearson and both φ bootstrap
  intervals too narrow (and even for independent sets, the run-of-4 interval
  fell somewhat below 95% coverage in Amendment 5's checks). Similar widths
  between the single-set and run-of-4 intervals do not show that sets are
  independent.
- **Limits of the sensitivity check:** Section 4 assumes one constant `r` on
  every test and evaluates every segment against the full exploratory split's
  test-size mix rather than segment-specific sizes.
- **Open questions about set 26 (2014-04-11 to 2014-04-15):** Which individual
  test or tests produced φ = 1,228, how skewed their arm counts and timestamps
  are, whether they point to a logging or cache fault, and whether the
  confirmatory split shows a matching spike around mid-April 2014, which would
  suggest a site-wide fault on those dates.
- **Question for the confirmatory split:** Whether the excess outside the window
  replicates in `before` and `after`, each on its own. The decision rule will be
  fixed in `docs/confirmatory_plan.md` before that split is downloaded for
  analysis. An accidental download on 2026-12-27 was deleted unopened
  (Amendment 6).
