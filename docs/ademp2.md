# Second simulation study plan (ADEMP): estimation methods and broken assumptions

**Status:** complete, 2026-12-29. Written before any simulation code for this study
exists and before any of its scenarios has been run. The aims, scenarios and predictions
were first committed as a draft earlier the same day. No part of the study may be run
before this version is on `main`.

The [first plan](ademp.md) covers the validity checks and the standard analysis of
a conversion rate. This plan covers the methods it left out (Amendment 1, change
10): Welch's t-test, the bootstrap, relative lift, CUPED and regression adjustment.
It follows the same ADEMP structure (Morris, White and Crowther, 2019,
[doi:10.1002/sim.8086](https://doi.org/10.1002/sim.8086)).

## Results already seen

These are performance numbers for the methods below that were seen before this plan
was written. They are disclosed here and are not results of this study.

- **Relative lift (Day 7).** With 1,000 users per arm and conversion rates of 0.5%
  and 1.5%, coverage of the 95% interval was 91.6% for the delta method and 96.3%
  for Katz (200,000 replications, missing intervals counted as misses). With a
  control rate of 40%, both were about 95%. The test suite repeats a smaller
  version of the first case.
- **Student's t-test (Audit 1).** It rejected 35.9% of A/A tests with 900 and 100
  users and standard deviations of 10 and 30. Student's test is not in this study.

The predictions below come from formulas. No simulation was run to choose the
scenarios.

## Aims

1. **Relative lift.** Measure how the coverage of the Katz and delta intervals, and
   the share of tests with no interval, change as the expected number of conversions
   per arm shrinks.
2. **Heavy-tailed revenue.** Measure whether skewed revenue and an unequal 90/10
   split push the coverage of Welch and bootstrap intervals below 95%, and whether
   the misses fall mostly on one side.
3. **Repeated sessions.** Measure how much the type I error rises, and coverage
   falls, when correlated sessions from the same randomized user are analysed as
   independent.
4. **CUPED and regression adjustment.** Check that a covariate measured before the
   experiment reduces variance by ρ² without bias, and measure the bias when the
   covariate was itself changed by the treatment.
5. **Novelty.** Measure the bias of a 14-day test against two different targets, the
   average effect over the 14 days and the lasting effect, when an initial effect
   fades.
6. **Segments.** Measure how often a split that differs between segments, but
   balances overall, produces a false effect and passes `srm_check`, and whether
   adjusting for segment removes that effect.

## Data-generating mechanisms

The study does not cross every factor. Each block has a few scenarios that differ in
one respect, so that a difference between them has one explanation. All values are
**choices** made for this study, not measurements of a real product.

As in the first plan, each user is assigned at random and independently, so arm sizes
vary around the numbers given. The probability of treatment is 0.5 unless a block
says otherwise.

### Block A: relative lift (scenarios 1–6)

Users convert independently, with probability p₀ in control and p₀(1 + lift) in
treatment.

| Scenario | p₀ | Users per arm | Expected control conversions | True lift |
|---:|---:|---:|---:|---:|
| 1 | 0.5% | 500 | 2.5 | 0% |
| 2 | 0.5% | 2,000 | 10 | 0% |
| 3 | 2% | 500 | 10 | 0% |
| 4 | 10% | 2,000 | 200 | 0% |
| 5 | 0.5% | 500 | 2.5 | +25% |
| 6 | 10% | 2,000 | 200 | +25% |

Scenarios 2 and 3 have the same expected number of conversions from different rates
and sample sizes. If their coverage matches, the number of conversions is what
matters.

**Prediction.** The interval is undefined when either arm has no conversions. That
happens in 15.7% of tests in scenario 1 and 12.2% in scenario 5, so coverage cannot
exceed 84.3% and 87.8% there, for either method.

### Block B: heavy-tailed revenue (scenarios 7–11)

Each user buys with probability 5%. A buyer's revenue is lognormal with μ = 0 and the
σ shown; everyone else has revenue 0. Both arms follow the same distribution, so the
true difference is 0. In the 90/10 split, treatment is the small arm.

| Scenario | σ | Split (control/treatment) | Total users | Expected buyers in treatment |
|---:|---:|---|---:|---:|
| 7 (base) | 1.5 | 90/10 | 10,000 | 50 |
| 8 | 1.5 | 50/50 | 10,000 | 250 |
| 9 | 1 | 90/10 | 10,000 | 50 |
| 10 | 2 | 90/10 | 10,000 | 50 |
| 11 | 1.5 | 90/10 | 2,000 | 10 |

A lognormal's skewness is (e^(σ²) + 2)√(e^(σ²) − 1): about 6, 33 and 414 at σ = 1, 1.5
and 2. Including the 95% of users with no revenue raises it to about 20, 131 and
1,807.

**Prediction.** With a 50/50 split, the skew of the two means cancels, so the misses
in scenario 8 fall equally on both sides and its type I error is not above 5%. With a
90/10 split, the small arm dominates. When that arm has no very large buyer, its mean
and its standard error are both too small, so most intervals that miss lie **below**
the true difference. Coverage is worst in scenarios 10 and 11.

### Block C: repeated sessions (scenarios 12–16)

There are 1,000 users per arm. The outcome of session j of user i is uᵢ + eᵢⱼ, where
both parts are normal with mean 0, var(uᵢ) = ICC and var(eᵢⱼ) = 1 − ICC. ICC is the
correlation between two sessions of the same user. The arms are identical, so the
true difference is 0, and treatment does not change the number of sessions. Outcomes
are normal so that this block does not mix correlation with heavy tails.

| Scenario | Sessions per user | ICC | Variance inflation | Predicted type I error |
|---:|---|---:|---:|---:|
| 12 | 1 | — | 1.0 | 5.0% |
| 13 | 5 | 0 | 1.0 | 5.0% |
| 14 | 5 | 0.05 | 1.2 | 7.4% |
| 15 | 5 | 0.3 | 2.2 | 18.6% |
| 16 | varies, mean 5 | 0.3 | 3.4 | 28.8% |

In scenario 16 the number of sessions is geometric: P(m) = 0.2 × 0.8^(m − 1) for
m = 1, 2, ….

**Prediction.** The variance inflation is 1 + (m* − 1) × ICC, where
m* = E[m²]/E[m]. This equals m when every user has m sessions, and 9 in scenario 16.
The predicted type I error is 2(1 − Φ(1.96/√inflation)). An analysis with one row per
user should stay at 5% throughout.

### Block D: CUPED and regression adjustment (scenarios 17–20)

There are 1,000 users per arm. The covariate X is standard normal and the outcome is
ρX + √(1 − ρ²)ε, with ε standard normal, so its correlation with X is ρ and its
variance is 1. The true effect is 0. In scenario 20 the analysis uses X + 0.2 for
treated users, as if the covariate had been measured after the treatment changed it.

| Scenario | ρ | Covariate | Predicted variance reduction | Predicted bias |
|---:|---:|---|---:|---:|
| 17 | 0 | measured before | 0% | 0 |
| 18 | 0.5 | measured before | 25% | 0 |
| 19 | 0.8 | measured before | 64% | 0 |
| 20 | 0.5 | changed by treatment | 25% | about −0.10 |

**Prediction.** The variance falls by ρ² (Deng, Xu, Kohavi and Walker, 2013). In
scenario 20 the bias is about −ρ × 0.2, and about 73% of A/A tests should be
significant.

### Block E: novelty (scenarios 21–24)

The test lasts 14 days. In each arm, 1,000 new users arrive each day (14,000 in
total), and each user is counted once, on the day of arrival. Control users convert
at 10%. On day d = 0, …, 13, the relative effect is L + 0.20 × 2^(−d/h), where L is
the lasting effect, 0.20 is the **extra** effect at launch and h is its half-life in
days.

| Scenario | Half-life h | Lasting effect L | True 14-day average | Predicted bias against the lasting effect | Predicted share significant |
|---:|---:|---:|---:|---:|---:|
| 21 | 2 days | 0% | +4.8% | +0.48 points | 27% |
| 22 | 2 days | +5% | +9.8% | +0.48 points | 77% |
| 23 | 5 days | 0% | +9.5% | +0.95 points | 73% |
| 24 | 5 days | +5% | +14.5% | +0.95 points | 97% |

L, the launch effect and the 14-day average are relative to the 10% control rate. The
bias is in percentage points of conversion.

**Prediction.** The estimate is unbiased for the 14-day average. The method is not
wrong; it answers a different question from the one a launch decision needs. In
scenarios 21 and 23, 27% and 73% of tests report a significant effect that will not
last. These are not type I errors, because the effect during the test is real.

**Simplification.** The effect depends on the day of the test. In a real product,
novelty depends on how long each user has seen the change.

### Block F: segments (scenarios 25–26)

There are 10,000 mobile users, who convert at 2%, and 10,000 desktop users, who
convert at 6%. The rates are the same in both arms, so the true effect is 0 in each
segment and overall.

| Scenario | Probability of treatment, mobile | Probability of treatment, desktop | Predicted difference | Predicted share significant |
|---:|---:|---:|---:|---:|
| 25 | 50% | 50% | 0 | 5% |
| 26 | 40% | 60% | +0.8 points (about +22%) | 82% |

**Prediction.** In scenario 26 the arms have equal expected sizes, so `srm_check` on
the totals flags no more than about 0.1% of tests. Run within each segment, it flags
almost all of them. Adjusting for segment brings the share significant back to 5%.

### Later scenario: realistic effects (scenario 27)

Amendment 1 of the first plan says that this study takes realistic effects from the
Upworthy empirical-Bayes step. That step comes after the other runs, so scenarios
1–26 use fixed effects. One more relative-lift scenario draws its effects from the
estimated Upworthy distribution. Its settings are fixed in a dated amendment after
that step and before the scenario is run. The Upworthy effects are for click rates,
so they are not used for revenue.

## Estimands

| Block | True value | Value |
|---|---|---|
| A | Relative lift, p₁/p₀ − 1 | 0 or 0.25 |
| B | Difference in mean revenue per user | 0 |
| C | Difference in mean outcome per session | 0 |
| D | Difference in mean outcome per user | 0 |
| E | (1) Average absolute effect over the 14 days; (2) lasting absolute effect | from the table; 0 or 0.5 points |
| F | Difference in conversion rate, within each segment and overall | 0 |

## Methods

All methods in a scenario are applied to the same simulated data. Every test is
two-sided at α = 0.05 and every interval is 95%.

| Method | Definition | Blocks |
|---|---|---|
| Katz and delta intervals | `proportion_lift` with `method="katz"` and `method="delta"` | A |
| Welch's t-test | `welch_ttest`, with one row per user unless stated | B, C, D |
| Welch, one row per session | `welch_ttest` on all sessions, as if they were independent | C |
| Welch, one row per user | `welch_ttest` on each user's mean outcome | C |
| Bootstrap | `bootstrap_diff_means` with **2,000** resamples; significant when the interval excludes 0 | B |
| CUPED | Welch on Y − θ̂(X − X̄), where θ̂ = cov(X, Y)/var(X) uses both arms together | D |
| Regression adjustment | OLS of the outcome on treatment and the covariate, with HC2 standard errors and a t distribution with N − 3 degrees of freedom | D, F |
| Two-proportion z-test | `two_proportion_ztest`, unpooled | E, F |
| SRM check | `srm_check` against 50/50 at α = 0.001, on the totals and within each segment | F |

"Unadjusted" means Welch in Block D and the z-test in Block F. In Block F the
covariate is an indicator for desktop.

**HC2.** Classical OLS assumes that every user has the same variance. In Block F the
variance is 0.0196 on mobile and 0.0564 on desktop. HC2 does not need that assumption,
and without a covariate it equals Welch's standard error.

**Bootstrap resamples.** The library's default is 10,000. The study uses 2,000 to save
time. With B resamples, the percentile interval covers at most
1 − 2(0.025(B − 1) + 1)/(B + 1), even if everything else is perfect: 94.90% at 2,000 and
94.98% at 10,000. The loss of 0.10 points is less than half of one Monte Carlo standard
error. As a check, the first 2,000 tests of scenario 7 are also analysed with 10,000
resamples, on the same data, and both coverages are reported.

CUPED and regression adjustment are not in the library yet. Their definitions are fixed
here, before their code is written.

## Performance measures

| Measure | Definition | Monte Carlo standard error (MCSE) |
|---|---|---|
| Coverage | Share of tests whose interval contains the true value | √(p(1 − p)/n_sim) |
| Share significant | Share of tests that reject "no effect"; the type I error when the true effect is 0 | √(p(1 − p)/n_sim) |
| Undefined intervals | Share of tests with no interval | √(p(1 − p)/n_sim) |
| Misses below and above | Share of tests whose interval lies entirely below, or above, the true value | √(p(1 − p)/n_sim) |
| Bias | Mean estimate minus the true value | S/√n_sim |
| Empirical SE | S, the standard deviation of the estimates | S/√(2(n_sim − 1)) |
| Variance reduction (Block D) | 1 − R, where R = S²(adjusted)/S²(unadjusted) | 2R√((1 − r²)/(n_sim − 1)) |

In the last row, r is the correlation between the adjusted and unadjusted estimates.

- A test with no interval counts as **not** covering the true value and as not
  significant.
- Bias is not reported for Block A, because relative lift is undefined when the control
  arm has no conversions.
- In Block B, bias and its MCSE are descriptive. With σ = 2, a few very large buyers can
  dominate both.

## Number of replications

Every scenario runs **n_sim = 8,000** tests, as in the first plan. The MCSE is 0.24
points for a coverage of 95% and at most 0.56 points for any share.

Cutting the number of tests would make every result less precise, so the bootstrap's
cost is reduced through its resamples instead. From Day 8's timing (1.3 seconds for
10,000 resamples of 10,000 rows), one process needs about 35 minutes for each of the
four scenarios with 10,000 users, 7 minutes for scenario 11 and 45 minutes for the
check at 10,000 resamples: about 3.2 hours in total. The other blocks are much cheaper.

A timing pilot may run first, with at most 100 tests per scenario and a different seed.
Its performance numbers are not looked at.

## Judging the results

The unit is a **check**: one method, in one scenario, against one true value. The same
scenario can pass against one true value and fail against another. Each check has one of
three labels, fixed here.

### Expected to pass (29 checks)

| Block | Checks | Count |
|---|---|---:|
| A | Katz and delta in scenarios 4 and 6 | 4 |
| B | Welch and bootstrap in scenario 8 | 2 |
| C | One row per user in 12–16; one row per session in 13 | 6 |
| D | Unadjusted, CUPED and regression in 17–19; unadjusted in 20 | 10 |
| E | The 14-day average in 21–24 | 4 |
| F | Unadjusted and adjusted in 25; adjusted in 26 | 3 |

In scenario 12 the two analyses are the same, so it counts once.

**Rule.** A check passes if its coverage is within 3.13 × 0.244 points of 95%, that is,
from **94.24% to 95.76%**. The 3.13 is the normal quantile for 29 checks (Bonferroni, as
in Amendment 1, change 3 of the first plan). In scenario 8 only the lower limit applies,
because heavy tails with equal arms can make intervals cautious, which is not a failure.

### Expected to fail (20 checks)

| Block | Checks | Prediction holds if |
|---|---|---|
| A | Katz and delta in 1 and 5 | Coverage is below 94.24%, and the share undefined is within 2 points of 15.7% and 12.2% |
| B | Welch and bootstrap in 7, 10 and 11 | Coverage is below 94.24%, and more than half of the misses are below (95% Clopper–Pearson lower limit above 50%) |
| C | One row per session in 14–16 | Coverage is below 94.24%, and the share significant is within 2 points of 7.4%, 18.6% and 28.8% |
| D | CUPED and regression in 20 | The bias is within 5% of −0.099 and −0.100, and the share significant is within 2 points of 72% and 73% |
| E | The lasting effect in 21–24 | The bias is within 5% of +0.484 points (21, 22) and +0.945 points (23, 24), and the share significant is within 2 points of 26.7%, 76.6%, 73.3% and 97.4% |
| F | Unadjusted in 26 | The share significant is within 2 points of 82.3% |

Two points is wider than 3 MCSE for any share. The extra room is there because the
predictions are themselves approximations. "Expected to fail" is a prediction, not a
requirement: if a method does better than predicted, the prediction was wrong, and the
report says so.

### Measured only (6 checks)

Katz and delta in scenarios 2 and 3, and Welch and the bootstrap in scenario 9. Ten
expected conversions, or σ = 1 with a 90/10 split, may or may not be enough. No
prediction is made, and no pass or fail is reported. These checks are planned, so they
are not called exploratory.

### Other predictions

- **Variance reduction, scenarios 17–19:** within 2 points or 3 MCSE, whichever is
  larger, of 0%, 25% and 64%, for CUPED and for regression.
- **No bias:** the bias is within 3.13 MCSE of 0 for the ten Block D checks and the four
  Block E checks that are expected to pass.
- **SRM check, scenario 26:** it flags at most 0.25% of tests on the totals, and at least
  99% within each segment.
- **Worst cases in Block B:** coverage is lower in scenarios 10 and 11 than in 7.

### Reporting

Every check is reported with its MCSE, whether or not it went as expected. A result that
does not match is a finding, and is not on its own evidence of a code error. If a bug is
found after a run, it is fixed, a dated amendment describes it, the affected scenarios
are run again, and both sets of results are reported.

## Reproducibility and seeds

- The master seed is **20261230**. It is not used in tests.
- `numpy.random.SeedSequence(20261230).spawn(27)`, created fresh in every run, gives one
  child per scenario. Scenario k uses child k − 1.
- Each child is split with `.spawn(3)`: the first stream generates the data, the second
  is for the bootstrap with 2,000 resamples, and the third is for the check with 10,000.
  All use the PCG64 generator.
- Tests of the simulation code use other seeds. They may check the generators, and any
  method in a clean scenario. No scenario with a check labelled "expected to fail" or
  "measured only" is run before its main run, except in the timing pilot.
- The blocks may run at different times, because CUPED and regression adjustment are
  written later. Each block runs once, after its code is tested and merged.
- The study stores the estimate, standard error, interval and decision for every test,
  and records the git commit, the Python, NumPy and SciPy versions, the master seed and
  the scenario number.

Any change to this plan after it is merged is a dated amendment, which states the reason
and which results had been seen.

## Not covered

- **Multiple testing.** Its rule was fixed in the DEVLOG before the analysis and
  checked on shuffled Upworthy clicks; see [the report](multiple_testing.md).
- **Duplicate and orphan records.** These checks follow exact rules and have unit
  tests (first plan, Amendment 8).
- **Several failures at once.** Each block breaks one assumption.
