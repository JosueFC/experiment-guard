# Confirmatory plan for the Upworthy set-level checks

Status: committed before the confirmatory split is downloaded for analysis. It
follows [ademp.md](ademp.md), Amendments 2 to 7, and fixes what counts as
confirming the excess dispersion outside the flagged window. Amendment 7 lists
where this plan departs from the earlier amendments.

## 1. Question and what is already known

This plan tests whether the excess count dispersion observed outside the archive
authors' flagged date window (2013-06-25 through 2014-01-10) replicates on the
confirmatory split, asking that question separately for `before` and for `after`.
On the exploratory split (see [upworthy_exploratory.md](upworthy_exploratory.md)),
pooled dispersion flagged 10 of 17 sets (58.8%, 95% interval 32.9% to 81.6%)
before the window with φ = 1.69, and 9 of 174 sets (5.2%, 95% interval 2.4% to
9.6%) after the window with φ = 8.84 (1.07 without one extreme set, set 26, in
an exploratory check). The decision rule and limits in section 3 were chosen
after seeing those exploratory results, while the confirmatory split remained
unopened. An accidental download is recorded in [ademp.md](ademp.md), Amendment 6;
no confirmatory data was opened or analysed before this plan was committed.

## 2. Data and code

- **Data:** the confirmatory split only, downloaded alone from its own link. The
  holdout split is not used.
- **Expected size:** 22,743 tests and 105,551 arms, the published counts. If they
  do not match, the run stops before any set-level statistic is computed. No test
  or arm is added, removed or changed to make them match. If our code is the
  cause, it is fixed, the cause goes in the devlog and the code gets a new frozen
  tag (Amendment 5, change 1.3). If the file matches its published SHA-256 and the
  published counts are wrong, the file is used as it is, and an amendment records
  the real counts before the run is started again.
- **Before the download:** the parts listed in Amendment 5, change 5 and
  everything in sections 3, 5 and 6 are implemented, tested on synthetic data,
  reviewed and tagged. The checks, set formation and segment rules are the
  ones used for the exploratory split.
- **One run:** the confirmatory run is made once, under the same tag rules as the
  exploratory run (Amendment 5, change 1), and is not repeated whatever the
  result.

If both splits have the same mix of dates, the number of complete sets will be:

| Segment | Exploratory | Confirmatory (expected) |
|---|---|---|
| before | 17 | about 80 |
| inside | 52 | about 245 |
| after | 174 | about 812 |

## 3. Decision rule

The rule is applied to `before` and to `after` separately. The segment inside the
window is a positive control and gets no verdict.

**Q1. Is there more dispersion than chance?** Yes, if the lower bound of the 97.5%
Clopper–Pearson interval for the share of sets flagged by pooled dispersion is
above 1%.

**Q2. Is a large excess ruled out?** Yes, if all of these hold:

1. the upper bound of the 95% Clopper–Pearson interval for the same share is
   below 10%;
2. the upper bound of the 95% φ interval from single sets is below 1.10;
3. the upper bound of the 95% φ interval from runs of 4 sets is below 1.10.

**Q3. Is the excess shown to be large?** Yes, if all of these hold:

1. the lower bound of the 95% Clopper–Pearson interval for the same share is
   above 10%;
2. the lower bound of the 95% φ interval from single sets is above 1.10;
3. the lower bound of the 95% φ interval from runs of 4 sets is above 1.10.

| Q1 | Q2 | Q3 | Verdict |
|---|---|---|---|
| yes | yes | no | Real but small |
| yes | no | yes | Real and large |
| yes | no | no | Real, size unclear |
| no | yes | no | Not confirmed, and not large |
| no | no | no | Inconclusive |

Q2 and Q3 cannot both be "yes", and Q3 cannot be "yes" when Q1 is "no", so every
result gets exactly one verdict. Bounds are compared before rounding. A bound
exactly equal to a limit does not meet it. The report lists every condition for
each segment, so a reader can see which ones decided the verdict.

The 97.5% level adjusts for testing two segments: under random equal assignment,
the chance of a wrong "yes" in Q1 is at most 1.25% for each segment and 2.5% for
both together. Q1 does not use φ, because Amendment 2, change 6.4 says that φ over
a segment is an estimate and not a test. In Q2 and Q3, φ is used only to judge
size, against 1.10 and never against 1 (Amendment 7, change 1).

The 10% share limit and the 1.10 φ limit are judgments about what counts as a
large excess, not external standards. For sets of similar size, they fit one
simple picture: if 10% of sets have twice the normal dispersion (φ = 2) and the
rest are clean, the segment's φ is 1.10 and about 10% to 11% of its sets are
flagged. Other patterns can meet one limit without the other. Both limits sit
well below the exploratory `before` result (58.8% flagged, 95% interval 32.9% to
81.6%; φ = 1.69). For `after`, 10% is just above the upper end of the exploratory
interval for the share (9.6%), and 1.10 is slightly above the φ of 1.07 seen
without set 26, but far below the full segment's φ of 8.84. Applied to the
exploratory split, the rule would call `after` "Real, size unclear", and `before`
would have too few sets.

## 4. How the rule behaves

Scratch simulations made while this plan was written: 5,000 made-up segments of
80 sets and 2,000 of 812 sets, with 1,000 resamples for each φ interval. The MCSE
is at most 0.7 percentage points for 80 sets and 1.1 for 812. Rows that start with
"like exploratory" draw sets from the exploratory results. In the "bad sets in a
row" rows, those sets have φ = 3 and the others are clean.

**80 sets, like `before`**

| If the truth is | Real but small | Real, size unclear | Real and large | Not confirmed, and not large | Inconclusive |
|---|---|---|---|---|---|
| no excess | 0% | 0.9% | 0% | 95.9% | 3.2% |
| r = 0.5% in every test | 0% | 2.2% | 0% | 89.3% | 8.5% |
| r = 0.95% in every test | 0% | 20.2% | 0% | 29.6% | 50.1% |
| 8 bad sets in a row | 0% | 100% | 0% | 0% | 0% |
| clean except one set like set 26 | 0% | 4.2% | 0% | 0% | 95.8% |
| like exploratory `before` | 0% | 0% | 100% | 0% | 0% |

**812 sets, like `after`**

| If the truth is | Real but small | Real, size unclear | Real and large | Not confirmed, and not large | Inconclusive |
|---|---|---|---|---|---|
| no excess | 0.8% | 0% | 0% | 99.2% | 0% |
| r = 0.5% in every test | 10.9% | 0% | 0% | 89.2% | 0% |
| r = 0.95% in every test | 95.6% | 0.1% | 0% | 4.4% | 0% |
| 12 bad sets in a row | 95.8% | 0% | 0% | 4.2% | 0% |
| 40 bad sets in a row | 0% | 100% | 0% | 0% | 0% |
| clean except one set like set 26 | 0% | 1.3% | 0% | 0% | 98.7% |
| like exploratory `after` | 0.4% | 99.6% | 0% | 0% | 0% |
| like exploratory `after` without set 26 | 99.8% | 0.2% | 0% | 0% | 0% |

**What `before` cannot show.** With 80 sets, Q1 needs at least 4 flagged sets and
Q2 allows at most 2, so `before` can never be "Real but small". That verdict needs
at least 114 sets. If the true excess in `before` is small, like r = 0.95% in every
test, it is inconclusive about half of the time. With fewer than 36 sets, Q2 cannot
be "yes" even if no set is flagged.

**What one extreme set can do.** In "like exploratory `after`", about 42 of 812
sets (5.2%) are flagged. The upper bound of the share is then about 6.9%, so the
share condition in Q2 is met. The verdict is still "Real, size unclear", because
99.1% of these segments contain at least one copy of set 26, and one copy raises φ
by about 1.7. In a clean segment, one such set makes the verdict "Inconclusive".
Section 5 therefore reports extreme sets separately.

## 5. Special cases

- **Two separate verdicts:** `before` and `after` each receive their own verdict,
  and no single verdict is given for "outside the window". The three "Real"
  verdicts mean that excess dispersion replicated in that segment. "Real, size
  unclear" is always reported with one of the two reasons below. "Not confirmed,
  and not large" means that Q1 did not find an excess and that a large one is ruled
  out; a small one may remain. "Inconclusive" means that the rule reaches no
  verdict on the segment as a whole; the extreme sets below may still show
  something. The rule never compares the segments, so different verdicts do not
  show that they differ.
- **Reasons for "Real, size unclear":** The reason is "the share and φ disagree" if
  one of them meets its conditions in Q2 while the other meets its conditions in
  Q3. For φ, this means both intervals. For example, few sets are flagged, but a
  few extreme sets make φ large. In every other case, the reason is "at least one
  interval is too wide to judge size".
- **Extreme sets:** In a segment with S complete sets, a set is extreme if its
  pooled p-value is below 0.01 / S. Under random equal assignment, the chance of
  any extreme set in a segment is about 1%. Every extreme set is listed beside the
  verdict with its dates, φ, share of the segment's total chi-square and number of
  tests with p < 0.5. Each one gets only the fixed claim in section 7, and the
  report states the 1% chance given here. Extreme sets stay in the segment and in
  every condition of the rule. They do not change a verdict, a limit or how sets
  are formed.
- **Fewer than 20 complete sets:** Amendment 4 withholds both φ intervals below 20
  complete sets, so Q2 and Q3 cannot be evaluated. The verdict for that segment is
  "Inconclusive (too few sets)", even if the share alone would meet Q1. The report
  still gives its set count, the flagged shares with their intervals, and φ, or
  "not estimable" if it has no complete set.
- **Positive control:** The segment inside the window passes if the lower bound of
  the 95% Clopper–Pearson interval for its share of sets flagged by pooled
  dispersion is above 50%. If it does not pass, or has fewer than 20 complete sets,
  the report says so first. Both verdicts are then still reported as computed, but
  are labelled "not confirmatory", permanently. The run is not repeated as a
  confirmatory run, and any later analysis of this split is exploratory.

## 6. Descriptive results

These are reported beside the verdicts and never change them:

1. The imbalance count: share of sets flagged, with its 95% interval.
2. The shares, φ and their intervals for the segment inside the window.
3. **Longer runs.** In a segment with at least 380 complete sets (20 runs of 19),
   a third φ interval resamples runs of 19 sets instead of 4. In `after`, 19 sets
   cover about 11 days, as 4 sets did in the exploratory split. The report says
   whether the verdict would change if this interval replaced the one from runs of
   4 sets. A change is not evidence of clustering, because it can also happen when
   sets are independent (Amendment 5, change 4). `before` is expected to have only
   about 4 such runs, which is too few for this interval.
4. **Without the worst 1% of sets.** The 1% of sets with the highest φ, rounded up,
   are removed from each segment, and the shares and φ are computed again, without
   intervals. If sets tie, the earlier set is removed first. Removing them cannot
   raise φ, so the results are not compared with 1% and 1.00. With no excess at
   all, this gives φ of about 0.994, and about 0.3% of sets flagged with 80 sets,
   0.2% with 245 and 0.1% with 812.
5. **Without sets near the window.** Every set that contains a test whose creation
   timestamp falls from 2013-05-26 to 2013-06-24, or from 2014-01-11 to
   2014-02-09, is removed. The sets are not formed again. The shares and φ are
   computed again, without intervals, and Q1 is checked again. If a "Real" verdict
   no longer meets Q1, the report says so in the same sentence as the verdict, and
   adds that having fewer sets can also cause this.
6. **The dates of exploratory set 26.** Every set that contains a test whose
   creation timestamp falls from 2014-04-11 to 2014-04-15 is listed with the same
   details as an extreme set. There is a matching spike only if at least one of
   them is an extreme set.
7. The number of tests on which the archive's `problem` flag and the window dates
   disagree (Amendment 3, change 2).

If a removal leaves no sets, the results are reported as "not estimable".

## 7. What a verdict does and does not mean

A flagged set supports only this claim:

> Counts in this set vary more than independent, equal-probability assignment allows. Possible causes include clumped assignment, arm-specific loss and unequal intended shares. Counts alone cannot say which.

A "Real" verdict supports only that counts in that segment vary more than
independent, equal-probability assignment allows. It does not prove clumped
assignment, and it cannot rule out arm-specific loss or small unequal intended
shares.

**The verdicts describe these months, not a long-run process.** A fault that
happens rarely may not appear in this split at all, and no interval can show what
was never observed. If the true process produced one extreme set in every 812, on
average, about 37% of segments of that size would contain none. "Not large"
therefore means not large in these sets.

**Clustering.** If bad sets cluster in time, all the intervals are too narrow. In
Amendment 4's scratch checks with bad sets in runs of about 4, nominal 95%
coverage fell to 62% to 67% for Clopper–Pearson, 58% to 64% for the single-set φ
interval and 73% to 83% for the interval from runs of 4. This does not raise the
false-alarm rate of Q1, because sets are independent under random equal
assignment. It does make the size less certain than the intervals suggest,
including in Q2 and Q3.

This risk is larger here than in the exploratory split. With about 4.7 times as
many tests over the same dates, a run of 4 sets covers about 2 days in `after`,
instead of 11, and about 7 or 8 days in `before`, instead of 35. A fault that
lasts several days therefore spans many more sets. Amendment 6 reports that the
Clopper–Pearson interval covers only 37% to 40% for runs of about 10 bad sets, and
23% to 29% for runs of about 20.

**The same site and dates.** Both splits come from the same site and the same
dates. A replicated excess is therefore unlikely to be chance, but it does not
show that the same excess would appear at another time or on another site.

## 8. What will not change after the data is downloaded

- The segment boundaries (2013-06-25 through 2014-01-10, inclusive) and the rule
  that a test is inside if any of its arms was created in the window.
- The creation timestamp rule, the exclusion of tests with no `created_at`, the
  tie-break order, the set size (20) and the minimum expected arm count (5).
- The two set-level checks, their thresholds (p < 0.01 for pooled dispersion; 16 or
  more of 20 tests with p < 0.5 for the imbalance count) and the exact wording of
  the claim for flagged sets.
- The three questions, their conditions, the confidence levels, the limits (1%, 10%
  and 1.10) and the names of the verdicts.
- The resampling settings: 10,000 resamples, runs of 4 and 19 sets, the minimum
  numbers of sets (20 and 380), and the seeds in Amendment 4, change 4 and
  Amendment 7, change 3.
- The special cases in section 5 and the descriptive results in section 6,
  including every date and limit given there.

Any analysis, subset, threshold or check that is not in this plan is labelled
**exploratory** and reported separately from the verdicts. It has no effect on
them.
