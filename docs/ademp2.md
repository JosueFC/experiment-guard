# Second simulation study plan (ADEMP): estimation methods and broken assumptions

**Status:** draft, written on 2026-12-29. The sections on methods, performance
measures, replications, the pass rule and seeds are still to be written. No
simulation code for this study may be written, and none of its scenarios may be
run, until the complete plan is on `main`.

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

## Not covered

- **Multiple testing.** Its rule was fixed in the DEVLOG before the analysis and
  checked on shuffled Upworthy clicks; see [the report](multiple_testing.md).
- **Duplicate and orphan records.** These checks follow exact rules and have unit
  tests (first plan, Amendment 8).
- **Several failures at once.** Each block breaks one assumption.

## Still to be written

- Methods: the exact version of each method, including the standard errors used with
  regression adjustment and the number of bootstrap resamples.
- Performance measures and their Monte Carlo standard errors.
- Number of replications for each block, and the compute budget.
- The pass rule for scenarios where a method should work, and how predictions are
  compared with results.
- The master seed and how it is split between scenarios.
