# Simulation study plan (ADEMP)

**Status:** plan only. Written on 2026-12-15, before any simulation code exists and
before any results have been seen. **Amended on 2026-12-21, 2026-12-23,
2026-12-25, 2026-12-26 (twice), 2026-12-27, 2026-12-28, 2026-12-29 (twice), 2026-12-30, 2026-12-31 (twice) and 2027-01-01 (twice); see
[Amendment 1](#amendment-1--2026-12-21),
[Amendment 2](#amendment-2--2026-12-23),
[Amendment 3](#amendment-3--2026-12-25),
[Amendment 4](#amendment-4--2026-12-26),
[Amendment 5](#amendment-5--2026-12-26),
[Amendment 6](#amendment-6--2026-12-27),
[Amendment 7](#amendment-7--2026-12-28),
[Amendment 8](#amendment-8--2026-12-29),
[Amendment 9](#amendment-9--2026-12-29),
[Amendment 10](#amendment-10--2026-12-30),
[Amendment 11](#amendment-11--2026-12-31),
[Amendment 12](#amendment-12--2026-12-31),
[Amendment 13](#amendment-13--2027-01-01),
[Amendment 14](#amendment-14--2027-01-01) and
[Amendment 15](#amendment-15--2027-01-02).** The original text below is
unchanged; each passage that an amendment changes carries a note pointing to it.

This document plans the simulation study that tests ExperimentGuard's validity
checks against experiments whose true effect and failures are known. It follows
the ADEMP structure of Morris, White and Crowther (2019), "Using simulation
studies to evaluate statistical methods", *Statistics in Medicine* 38(11):
2074–2102, [doi:10.1002/sim.8086](https://doi.org/10.1002/sim.8086).

ADEMP stands for **A**ims, **D**ata-generating mechanisms, **E**stimands,
**M**ethods and **P**erformance measures.

## Pre-registration and amendments

This plan is pre-registered in spirit. It is committed to `main` before any
simulation code is written and before any result is seen, so that the design
cannot be tuned to the results.

- No performance results appear in this document.
- Any change made after simulation code exists is recorded in the
  [Amendments](#amendments) section with its date, the reason, and whether any
  result had been seen at the time.
- A timing pilot (see [Compute](#compute)) may run before the main study. Its
  outputs are used only to measure run time, and its performance numbers are
  neither inspected nor reported.

> **Clarified (Amendment 12, changes 1, 2, 5 and 6):** what the pilot times and
> keeps, when it is valid, and how its results file is handled.

> **Note (Amendment 1):** the Amendments section discloses performance numbers
> that an independent code audit computed before the amendment. They are
> disclosed there, not used as results.

## Aims

1. **Primary analysis under clean conditions.** Check that the library's
   standard two-arm analysis of a conversion rate has a type I error close to
   the nominal 5%, power close to its nominal value, negligible bias, and 95%
   confidence intervals with close to 95% coverage, when nothing is wrong with
   the experiment.
2. **Detection of failures.** Measure how often each validity check flags the
   failure it is designed for (detection rate) and how often it raises a false
   alarm when the failure is absent, for:
   - sample ratio mismatch (SRM) caused by differential loss of users,
   - correlated (clustered) assignment analysed as if units were independent,
   - peeking, meaning repeated significance tests with stopping at the first
     significant look.
3. **Consequences of failures.** Quantify how much each failure distorts the
   naive analysis (inflated type I error, bias, under-coverage), so that a
   flag can be explained to a user in terms of what goes wrong if they ignore
   it.
4. **Corrected methods.** Check that the corrected analysis the library offers
   for each failure (cluster-robust standard errors, alpha spending for
   repeated looks) restores type I error and coverage.

> **Amended (Amendment 1, changes 2, 3, 4 and 5):** "Close to" in Aim 1 is
> replaced by an exact pass rule. The library's standard analysis is the
> unpooled z-test. Aim 2's clustered-assignment item is split into clumped
> assignment (detected by a count-dispersion test) and outcome correlation
> (the source of harm). Aim 4 is removed.
>
> **Amended (Amendment 2, changes 1 and 2):** the clumped-assignment item
> becomes "excess count dispersion across a set of experiments", measured by
> two set-level checks. They claim only that counts vary more than random
> equal assignment allows, not that assignment was clumped.

**Out of scope for this study:** the multiple testing check and the duplicate
and missing events checks. They need a different data-generating mechanism
(many metrics or variants per experiment, and event-level logs), and will get
their own ADEMP plan, added as an amendment or a separate document before their
simulation code is written.

> **Amended (Amendment 1, change 10):** the second ADEMP plan also covers
> Welch's t-test, the bootstrap, relative lift, CUPED, regression adjustment
> and the misspecification scenarios.

> **Amended (Amendment 8):** the simulator may create a log of conversions with
> planted duplicates, for tests and the demo only. No rates are reported from it.

> **Amended (Amendment 9):** the second plan is [ademp2.md](ademp2.md). It does
> not cover the multiple testing check or the duplicate and missing events checks.

## Data-generating mechanisms

Each simulated experiment is a two-arm test (control and treatment) with a
binary outcome per user (converted or not) and an intended 50/50 allocation.

### Factors and levels

| Factor | Symbol | Levels | "No error" level |
|---|---|---|---|
| Sample size per arm (intended) | n | 1,000; 10,000; 100,000 | — |
| Baseline conversion rate (control) | p₀ | 0.01; 0.05; 0.20 | — |
| True effect (absolute difference p₁ − p₀) | θ | 0 (null); δ₅₀; δ₈₀ | — |
| Allocation error: share of treatment users lost | λ | 0; 0.005; 0.01; 0.02 | λ = 0 |
| Peeking: number of equally spaced looks | K | 1; 5; 20 | K = 1 |
| Assignment correlation: intra-cluster correlation | ρ | 0; 0.01; 0.05 | ρ = 0 |

> **Amended (Amendment 1, change 2):** a clumping size m is added: m = 1
> (individual assignment) everywhere except the correlation and combined
> blocks, which use m = 10. The "no error" level for clumping is m = 1.

**True effect.** δ₅₀ and δ₈₀ are the absolute differences that give 50% and
80% nominal power for a two-sided z-test at α = 0.05 with unpooled variance, for
that cell's n and p₀. They solve

$$
\delta = (z_{0.975} + z_{1-\beta})\sqrt{\frac{p_0(1-p_0) + (p_0+\delta)(1-p_0-\delta)}{n}}
$$

with z₀.₉₇₅ = 1.960 and z₁₋β = 0 (50% power) or 0.842 (80% power). Calibrating
the effect to power, rather than using one fixed lift, keeps every cell
informative: a fixed 2% lift would have power near 5% at n = 1,000 and near
100% at n = 100,000. The computed values are:

| n per arm | p₀ | δ₅₀ (relative lift) | δ₈₀ (relative lift) |
|---:|---:|---:|---:|
| 1,000 | 0.01 | 0.01078 (107.8%) | 0.01681 (168.1%) |
| 1,000 | 0.05 | 0.02087 (41.7%) | 0.03093 (61.9%) |
| 1,000 | 0.20 | 0.03616 (18.1%) | 0.05231 (26.2%) |
| 10,000 | 0.01 | 0.00295 (29.5%) | 0.00434 (43.4%) |
| 10,000 | 0.05 | 0.00622 (12.4%) | 0.00899 (18.0%) |
| 10,000 | 0.20 | 0.01120 (5.6%) | 0.01608 (8.0%) |
| 100,000 | 0.01 | 0.00089 (8.9%) | 0.00129 (12.9%) |
| 100,000 | 0.05 | 0.00193 (3.9%) | 0.00277 (5.5%) |
| 100,000 | 0.20 | 0.00352 (1.8%) | 0.00504 (2.5%) |

The simulation code will recompute these values from the formula and fail if
they differ from this table in the fifth decimal place.

> **Amended (Amendment 1, change 7):** the table was computed with exact
> normal quantiles (1.959964 and 0.841621). The rounded values in the text are
> for display only, and the code uses the exact quantiles.

### How each failure is generated

- **Clean experiment.** Each arm has n users. Control users convert with
  probability p₀ and treatment users with p₁ = p₀ + θ, independently.
- **Allocation error (SRM).** After assignment, a share λ of treatment-arm users
  is lost before analysis, as with a logging bug that drops users who bounce.
  Lost users are drawn only from treatment users who did not convert. The
  observed treatment arm therefore has n(1 − λ) users and an inflated
  conversion rate, so SRM both shifts the observed allocation (for example to
  49.75% treatment at λ = 0.01) and biases the effect estimate. This is the
  case where an SRM flag matters most.
- **Peeking.** The analyst runs the test at K equally spaced looks, after
  n/K, 2n/K, …, n users per arm, and stops at the first look with p < 0.05.
  K = 1 is a single analysis at the planned sample size.
- **Assignment correlation.** Users come in clusters of m = 10 (for example
  households or accounts), and whole clusters are assigned to an arm. Within a
  cluster, the conversion probability is drawn from a Beta distribution with
  mean equal to the arm's rate and intra-cluster correlation ρ, that is
  Beta(p(1 − ρ)/ρ, (1 − p)(1 − ρ)/ρ). The design effect is 1 + (m − 1)ρ, so
  1.00, 1.09 and 1.45 for ρ = 0, 0.01 and 0.05. Each arm has n/m clusters
  (100, 1,000 or 10,000).

> **Amended (Amendment 1, changes 1, 2 and 6):** users (or clusters, when
> m = 10) are assigned to treatment independently with probability 0.5, so
> arm sizes are random rather than exactly n. Lost users number
> Binomial(N_T, λ), still drawn only from non-converters. Peeking looks fall
> after 2n·k/K users have enrolled in total. In the combined block, losses
> happen as users enrol, without regard to cluster.

> **Amended (Amendment 10, changes 1 to 3):** with K > 1, looks are timed on
> users enrolled before loss. In the combined block, whole clusters enrol at
> one look, and the steps at each look are fixed.

### Design: fractional, 243 scenarios

The full factorial design would have 3 × 3 × 3 × 4 × 3 × 3 = **972**
scenarios. Most of them combine several failures at once, which answers no aim
directly and multiplies compute. The study instead uses a fractional design
built around a fully crossed core:

| Block | Factors varied | Failure levels | Scenarios |
|---|---|---|---:|
| Core (clean) | n × p₀ × θ, fully crossed | λ = 0, K = 1, ρ = 0 | 27 |
| SRM | core × λ | λ ∈ {0.005, 0.01, 0.02} | 81 |
| Peeking | core × K | K ∈ {5, 20} | 54 |
| Correlation | core × ρ | ρ ∈ {0.01, 0.05} | 54 |
| Combined | core × one combination | λ = 0.01, K = 5, ρ = 0.01 | 27 |
| **Total** | | | **243** |

Every failure level is crossed with all 27 core cells, including the null
θ = 0 cells, so type I error and false alarms are measured for every failure.
The core block is the "no error" reference that each failure block is
compared with. The combined block checks that the checks still work, and do not
mask each other, when several failures are present together. Scenarios are
numbered 1 to 243 in the order of this table, with the factors inside a block
varied in the order n, p₀, θ, then the failure factor.

> **Amended (Amendment 1, changes 2 and 9):** the correlation block becomes
> core × ρ ∈ {0, 0.01, 0.05} at m = 10 (81 scenarios), so the design has
> **270** scenarios. Inside a block, n varies slowest and the failure factor
> fastest.

## Estimands and targets

| Target | Definition | Used for |
|---|---|---|
| θ | True absolute difference in conversion rate, p₁ − p₀, over the whole randomized population (intention to treat, including any users later lost) | Bias, empirical SE, coverage |
| H₀: θ = 0 | Null hypothesis of no effect, true when θ = 0 | Type I error (θ = 0) and power (θ ≠ 0) |
| Failure present | Whether the scenario has the failure a check targets (λ > 0, K > 1 or ρ > 0) | Detection rate (present) and false alarm rate (absent) |

θ is defined on the randomized population on purpose: when users are lost
selectively, the naive estimate targets a different quantity, and that gap is
the bias the SRM check is meant to warn about.

> **Amended (Amendment 1, change 2):** for the count-dispersion check,
> "failure present" means m > 1.
>
> **Amended (Amendment 2, changes 2 and 5):** for the set-level checks, each
> mechanism in the count-only block is reported separately, with no
> "correct cause" measure. The SRM check's false-alarm rate is measured only
> in scenarios with m = 1 and λ = 0.

## Methods

All methods are applied to the same simulated data set within each
replication, so comparisons between methods use common random numbers.

**Effect estimation and testing**

| Method | Description |
|---|---|
| Naive analysis | Difference in observed proportions, Wald (unpooled) standard error, two-sided z-test at α = 0.05, 95% Wald confidence interval. Applied at the final look, or at the stopping look when K > 1. |
| Cluster-robust analysis | Same estimator with a cluster-robust (CR1) standard error over clusters. Evaluated in all scenarios, since it should match the naive analysis when ρ = 0. |
| Alpha-spending analysis | Lan–DeMets O'Brien–Fleming-type alpha spending over the K looks, overall α = 0.05. Evaluated when K > 1. |

> **Amended (Amendment 1, changes 4 and 5):** the cluster-robust and
> alpha-spending rows are removed. A pooled z-test is added as a comparison
> method, evaluated for type I error in the core block.

**Validity checks**

| Check | Test | Flags when |
|---|---|---|
| SRM | Chi-square goodness of fit of observed arm counts against the intended 50/50 split | p < 0.001 |
| Correlated assignment | One-way ANOVA F-test of between-cluster variance in conversion (H₀: ρ = 0), using the cluster identifier | p < 0.01 |
| Peeking | Reads the recorded analysis looks; flags more than one uncorrected look | K > 1 and no correction |

> **Amended (Amendment 1, change 2):** the ANOVA F-test is replaced by a
> count-dispersion test on sets of M = 20 experiments, which flags when
> p < 0.01.
>
> **Amended (Amendment 2, change 1):** Amendment 1's statistic is replaced by
> two label-free set-level checks: pooled dispersion (primary) and a count of
> imbalanced tests (secondary).

> **Clarified (Amendment 10, changes 5 and 6):** with K > 1, every analysis
> and the SRM check use the data at the stopping look, and the peeking check
> reads the planned K.

The peeking check is deterministic given the look log, so its detection rate is
1 and its false alarm rate is 0 by construction. They will be reported as a
check on the code, and the study's interest for peeking is Aim 3 (how much
naive peeking inflates type I error) and Aim 4 (whether alpha spending fixes
it).

The thresholds above are fixed now and will not be changed after results are
seen, except through a dated amendment.

## Performance measures

For each scenario, with n_sim replications, estimates θ̂ᵢ, standard errors
SEᵢ and decisions in replication i:

| Measure | Estimate | Monte Carlo standard error (MCSE) |
|---|---|---|
| Bias | (1/n_sim) Σ θ̂ᵢ − θ | √(S²/n_sim), where S² is the sample variance of θ̂ᵢ |
| Empirical SE | S | S / √(2(n_sim − 1)) |
| Coverage of 95% CI | share of CIs that contain θ | √(C(1 − C)/n_sim) |
| Type I error (θ = 0) | share rejecting H₀ | √(p(1 − p)/n_sim) |
| Power (θ ≠ 0) | share rejecting H₀ | √(p(1 − p)/n_sim) |
| Detection rate (failure present) | share of replications the check flags | √(p(1 − p)/n_sim) |
| False alarm rate (failure absent) | share of replications the check flags | √(p(1 − p)/n_sim) |

These are the formulas in Table 6 of Morris, White and Crowther (2019).
Every reported performance value will carry its MCSE.

> **Amended (Amendment 1, change 2):** for the count-dispersion check, the
> unit is a set of experiments, and n_sim is the number of sets.
>
> **Amended (Amendment 2, change 3):** the count-only block runs 10,000 sets
> per scenario.

> **Amended (Amendment 10, changes 7 and 8):** how SRM rates are reported with
> K > 1, and what is stored about non-finite analyses.

> **Amended (Amendment 13):** which MCSE the null-calibration pass rule uses,
> and its limits as counts.

## Number of replications per scenario

### Formulas

For any measure that is a proportion p (type I error, power, coverage,
detection or false alarm rate):

$$
\mathrm{MCSE}(\hat p) = \sqrt{\frac{p(1-p)}{n_{\text{sim}}}}
\quad\Longrightarrow\quad
n_{\text{sim}} = \frac{p(1-p)}{\mathrm{MCSE}^2}
$$

When p is unknown, p = 0.5 is the worst case because p(1 − p) is largest
there.

For bias, MCSE = √(Var(θ̂)/n_sim). Stating the target as a fraction k of the
empirical SE gives n_sim = 1/k².

For the empirical SE, MCSE/SE ≈ 1/√(2(n_sim − 1)), so a relative target r gives
n_sim = 1 + 1/(2r²).

### Targets and the n_sim they require

| Measure | Assumed value | Target MCSE | Calculation | n_sim |
|---|---|---|---|---:|
| Type I error | p = 0.05 | 0.0025 | 0.05 × 0.95 / 0.0025² | **7,600** |
| Coverage | p = 0.95 | 0.005 | 0.95 × 0.05 / 0.005² | 1,900 |
| Power | p = 0.5 (worst case) | 0.01 | 0.5 × 0.5 / 0.01² | 2,500 |
| Detection rate | p = 0.5 (worst case) | 0.01 | 0.5 × 0.5 / 0.01² | 2,500 |
| SRM false alarm rate | p = 0.001 | 0.0005 | 0.001 × 0.999 / 0.0005² | 3,996 |
| Bias | — | 0.05 × empirical SE | 1 / 0.05² | 400 |
| Empirical SE | — | 2% of SE | 1 + 1/(2 × 0.02²) | 1,251 |
| *Reference only:* any proportion | p = 0.5 (worst case) | 0.0025 | 0.5 × 0.5 / 0.0025² | 40,000 |

Type I error gets the tightest target because it is the measure the study is
mainly about: an MCSE of 0.0025 means a 95% Monte Carlo interval of about
±0.005 around the estimate, enough to tell 5% from 6%. Power and detection
rates only need to be read to about ±0.02, so 0.01 is enough for them. The
last row shows what holding every proportion to 0.0025 in the worst case would
cost (40,000 runs per scenario) and is not adopted.

### Chosen value

The largest requirement is 7,600 (type I error). **Every scenario runs
n_sim = 8,000 replications**, 7,600 rounded up, so every target above is met.
At 8,000 replications the achieved MCSEs are:

| Measure | Achieved MCSE at n_sim = 8,000 |
|---|---|
| Type I error at 0.05 | 0.00244 |
| Coverage at 0.95 | 0.00244 |
| Power or detection, worst case 0.5 | 0.00559 |
| SRM false alarm at 0.001 | 0.00035 |
| Bias | 0.011 × empirical SE |
| Empirical SE | 0.8% of SE |

These values were computed from the formulas and checked against a quick
binomial simulation, which gave the same MCSEs to the fourth decimal place.

Inflated type I error under peeking may be well above 5% (for example 0.25),
where the MCSE at 8,000 runs is 0.0048. That is still precise enough for the
claim the study makes about it, which is the size of the inflation.

> **Amended (Amendment 1, change 2):** the count-dispersion check runs on
> 4,000 sets of 20 experiments per scenario, giving an MCSE of 0.0016 for a
> false-alarm rate of 0.01 and at most 0.0079 for detection.
>
> **Amended (Amendment 2, change 3):** count-dispersion sets inside the 270
> two-arm scenarios are dropped. The set-level checks are evaluated in a
> separate count-only block with 10,000 sets of 20 per scenario.

### Compute

- **Scenarios:** 243.
- **Simulated experiments:** 243 × 8,000 = **1,944,000**.
- **Users represented:** each block of 27 scenarios covers
  2 × (1,000 + 10,000 + 100,000) × 3 × 3 = 1,998,000 users per replication.
  The 9 blocks of 27 (core, three SRM levels, two peeking levels, two
  correlation levels, combined) give 17,982,000 users per replication, and
  **about 143.9 billion users** over 8,000 replications.

Generating 143.9 billion individual users is not practical, so the code will
draw sufficient statistics instead of individual rows: binomial counts per arm
(per look when K > 1), Beta-binomial counts per cluster when ρ > 0, and the
number of lost non-converters when λ > 0. This gives the same distribution of
everything the methods use. The largest per-experiment cost is the clustered
scenarios at n = 100,000, with 20,000 clusters.

A timing pilot of 100 replications per scenario will be run to estimate wall
time before the main study. If the main study would take more than 24 hours on
one machine, the work will be split across processes by scenario, which does
not change any result because each scenario has its own random stream.

> **Amended (Amendment 1, changes 2 and 9):** with 270 scenarios, the main
> study simulates 270 × 8,000 = **2,160,000** experiments. The 10 blocks of
> 27 represent 19,980,000 users per replication, **about 159.8 billion
> users** over 8,000 replications, 11% more than before. The count-dispersion
> sets add 270 × 4,000 × 20 = 21.6 million draws of arm counts only, which
> cost little.
>
> **Amended (Amendment 2, change 3):** those sets are replaced by the
> count-only block: 16 × 10,000 × 20 = 3.2 million experiments of arm counts
> only.

> **Clarified (Amendment 11, changes 1 to 6):** the timing pilot's seed, how it
> runs, what is timed and kept, and when the main run is split.

> **Amended (Amendment 12, changes 1 to 8):** one timer around the whole run
> replaces per-scenario times, and the pilot's conditions and reruns are fixed.
>
> **Amended (Amendment 14, changes 8 and 13):** reruns, pilots after the main run
> has started, and split runs.

## Reproducibility and seeds

- One master seed, **20261215**, fixed now.
- `numpy.random.SeedSequence(20261215).spawn(243)` gives one independent child
  stream per scenario, indexed by scenario number. Each scenario uses the PCG64
  generator from its own child, so scenarios can run in any order, in
  parallel, or be rerun alone and give the same numbers.
- Replications within a scenario run in a fixed order from that scenario's
  stream.
- The study stores the estimate, standard error, CI, and every check decision
  for each replication, not only the summaries, so that every performance
  measure and its MCSE can be recomputed, and any replication with an error or
  non-finite estimate can be counted and reported rather than silently dropped.
- Each results file records the git commit, Python, NumPy and SciPy versions,
  the master seed and the scenario number.

> **Amended (Amendment 1, changes 2 and 9):** the call becomes
> `SeedSequence(20261215).spawn(270)`, always created fresh. Scenario k
> (1–270) uses child k − 1. Count-dispersion sets use `child.spawn(1)[0]`;
> the main replications keep using the child itself.
>
> **Amended (Amendment 2, change 4):** the call becomes
> `SeedSequence(20261215).spawn(286)`. Scenarios 1–270 keep exactly the
> streams they had, and the count-only block uses children 270–285. The
> `child.spawn(1)[0]` streams are no longer used.

> **Extended (Amendment 10, change 4):** the order of random draws with K > 1
> is fixed.

> **Extended (Amendment 11, change 1):** the timing pilot has its own master
> seed, `20270101`.

> **Extended (Amendment 14):** how the main run is resumed, rerun and reported,
> and the one use of the main seed outside it.

## Amendments

### Amendment 1 — 2026-12-21

**Reason.** An independent code audit of commit e691641 (Audit 1) found that
parts of this design could not produce the measures it promised. This
amendment is made after simulation code existed (`simulate.py`) and before any
pilot or main runs. Finding numbers refer to the audit report.

**Results seen before this amendment.** The audit computed:

- SRM detection and false-alarm rates under the original fixed arm sizes,
  which were always 0 or 1 per cell;
- SRM rates it estimated under random assignment: about 0.15 at n = 100,000
  and λ = 0.01, 0.89 at λ = 0.02, and 0.001 at λ = 0;
- the ANOVA F-test's false-alarm rate in one cell: 0.027 with the arm left out
  of the model, 0.010 with it in;
- Student's t-test rejecting 35.9% of A/A tests in a 900/100 case outside this
  plan.

No other performance results have been seen.

**Changes.**

1. **Random assignment (finding 1).** Each of the 2n intended users is
   assigned to treatment independently with probability 0.5, so arm sizes are
   binomial. Under allocation error, the number of lost treatment users is
   Binomial(N_T, λ), drawn only from non-converters as before. SRM detection
   and false-alarm rates are now informative instead of always 0 or 1.

2. **Clumped assignment, separated from outcome correlation (findings 2 and 3;
   also found while writing this amendment).**
   1. Clumping size m and outcome correlation ρ are separate factors. Clumping
      changes how arm counts vary; outcome correlation changes how much the
      naive analysis is harmed, through the design effect 1 + (m − 1)ρ. The
      core, SRM and peeking blocks use m = 1 (individual assignment). The
      correlation and combined blocks use m = 10, with whole clusters
      assigned to an arm with probability 0.5.
   2. The correlation block gains ρ = 0 at m = 10 (clumped but harmless). It
      becomes core × ρ ∈ {0, 0.01, 0.05} = 81 scenarios, and the design has
      270 scenarios in total.
   3. The cluster ANOVA F-test is replaced by a count-dispersion test, the
      same test that will run on the Upworthy archive's per-arm totals. Its
      unit is a set of M = 20 experiments from one scenario. For experiment i,
      zᵢ is the signed standardized deviation of the treatment share from 0.5.
      The statistic is the sample variance of z₁, …, z_M. Under random
      assignment, (M − 1)·Var(z) follows χ²(M − 1), and the check flags when
      p < 0.01. Centring on the set's mean makes the check respond to
      clumping, not to a consistent loss of treatment users, which the SRM
      check covers.
   4. For the count-dispersion check, "failure present" means m > 1.
   5. Count-dispersion sets need only arm counts, so they are generated
      separately: 4,000 sets per scenario, from `child.spawn(1)[0]` of that
      scenario's child stream. The main replications keep using the child
      itself. The MCSE is 0.0016 for a false-alarm rate of 0.01 and at most
      0.0079 for detection.

3. **Null-calibration pass rule (finding 7).** Aim 1's "close to the nominal
   5%" is made exact. A core null cell passes if its type I error lies within
   z × MCSE of 0.05, with z adjusted for the 9 core null cells (Bonferroni,
   z = 2.77). A core cell's coverage passes if it lies within z × MCSE of
   0.95, adjusted for the 27 core cells (z = 3.11). Every cell is reported
   whether it passes or not. A cell that fails is reported as a finding about
   the method, not taken as evidence of a code error.

   > **Settled (Amendment 13):** the MCSE is taken at the nominal level, and
   > the limits are whole counts.

4. **Aim 4 removed (finding 4).** Alpha spending and cluster-robust (CR1)
   standard errors are out of scope for the project, so both rows are removed
   from the Methods table. Aim 3 measures coverage after peeking using the
   naive Wald interval at the stopping look.

5. **Standard analysis (finding 5).** The naive analysis (unpooled Wald test
   and interval) is the library's default and the analysis Aim 1 evaluates. A
   pooled z-test is added as a comparison method, evaluated for type I error
   in the core block.

6. **Combined block (finding 6).** Users are lost as they enrol: at each look,
   each newly enrolled treatment non-converter is lost with the probability
   that gives an expected share λ of the arm. Lost users are chosen without
   regard to cluster, so cluster sizes become uneven.

7. **Quantiles (finding 10).** The effect table uses exact normal quantiles,
   z₀.₉₇₅ = 1.959964 and z₀.₈ = 0.841621. The rounded values in the text are
   for display only. The table stands.

8. **Empty looks (finding 11).** A non-finite p-value at an interim look means
   "continue". At the final look it counts as no rejection, and a missing
   interval counts as not covering θ. Such replications are counted and
   reported, as the Reproducibility section already requires.

   > **Clarified (Amendment 10, change 8):** a zero standard error counts as a
   > non-finite p-value and a missing interval. Looks with a non-finite p-value
   > are counted.

9. **Numbering and seeds (finding 12).** Scenarios are numbered 1–270 in the
   order of the design table. Inside a block, factors vary in the order n,
   p₀, θ, failure factor, with n varying slowest and the failure factor
   fastest. Scenario k uses child k − 1 of `SeedSequence(20261215).spawn(270)`,
   created fresh in every run, because `spawn` is stateful.

10. **Methods not covered here (finding 8).** Welch's t-test, the bootstrap,
    relative lift, CUPED, regression adjustment, and the heavy-tailed,
    repeated-session, novelty and segment scenarios get a second ADEMP plan,
    committed before their simulation code. Effects in this plan stay
    power-calibrated. The second plan draws realistic effects from the
    Upworthy empirical-Bayes step.

### Amendment 2 — 2026-12-23

**Reason.** On Day 14, the Upworthy exploratory split turned out not to fit the
count-dispersion statistic defined in Amendment 1. The split has 4,873 tests
and 22,666 arms, but only 127 tests have two arms, and its arms carry no
control or treatment labels that mean the same thing across tests. Amendment
1's statistic, a signed deviation of the treatment share from 0.5, needs a
labelled treatment arm in a two-arm test. A review of a draft of this
amendment (not committed) also found that the statistic does not fully cancel
a steady loss of treatment users when test sizes vary, because the shift in
each test's z grows with the square root of its size. This amendment replaces
it with two checks that need no labels, work for any number of arms, and make
a narrower claim. It is made before any count-dispersion statistic has been
computed on Upworthy, and before any pilot or main simulation runs.

**Results and information known before this amendment.**

- Per-test SRM chi-square against equal shares, flagging at p < 0.001, on the
  exploratory split (Day 14): 735 of 1,050 tests (70.0%) inside the authors'
  flagged date window, and 18 of 3,823 (0.5%) outside it. Outside the window,
  about 3.8 flags are expected under equal allocation; 18 or more has a
  probability of about 1 in 8 million.
- Descriptive counts of the exploratory split: tests, arms, and the number of
  two-arm tests.
- The archive authors' explanation: a misconfigured third-party cache that
  likely served one arm at a time, so assignment came in blocks of time; and
  that the window's dates were found by examining imbalanced tests, probably
  across the whole archive, including the unopened confirmatory split.
- A reviewer's synthetic scratch simulation, using no Upworthy data, computed:
  Amendment 1's statistic firing in 74% of sets under a steady 5% treatment
  loss with varying test sizes (nominal 1%); for the pooled statistic below
  with M = 20 and clumps of 2, power of 54% with two arms and 98% with five;
  for the count of imbalanced tests below, 61% in the five-arm case; the share
  of five-arm tests with SRM p < 0.001 under clumps of 10 (76%, and 65% with
  four arms); and a pooled ratio of about 2.7 when one arm of five loses 5% at
  16,500 impressions.

No count-dispersion statistic has been computed on Upworthy, no simulation
results from this plan have been seen, and the confirmatory split has not been
downloaded.

**Changes.**

1. **Two label-free set-level checks (replaces Amendment 1, change 2.3).** For
   experiment i with kᵢ ≥ 2 arms, let Xᵢ be its SRM chi-square statistic
   against the intended shares (equal unless stated), with dfᵢ = kᵢ − 1, and
   pᵢ its p-value. For a set of M = 20 experiments:
   1. **Pooled dispersion (primary).** Compare ΣXᵢ with a chi-square
      distribution on Σdfᵢ degrees of freedom; flag when p < 0.01. Report
      φ = ΣXᵢ / Σdfᵢ, which is close to 1 under random equal assignment.
   2. **Count of imbalanced tests (secondary).** Count the experiments with
      pᵢ < 0.5 and compare with Binomial(20, 0.5); flag at 16 or more, an
      exact level of 0.59%. One badly broken experiment cannot trigger this
      check on its own.

   An experiment with any arm whose expected count is below 5 is excluded
   before sets are formed, and the number excluded is reported.

2. **The claim (replaces Amendment 1, changes 2.3 and 2.4 on this point).**
   With interchangeable arms, counts alone cannot tell clumped assignment
   from arm-specific loss or unequal intended shares. When either check fires,
   ExperimentGuard reports exactly this, and nothing stronger:

   > Counts in this set vary more than independent, equal-probability
   > assignment allows. Possible causes include clumped assignment,
   > arm-specific loss and unequal intended shares. Counts alone cannot say
   > which.

   No comparison of large and small tests is used to attribute a cause:
   time-based clumps grow with traffic, so such a comparison would misattribute
   them. A test of homogeneity across experiments, which can separate some
   causes when arm labels mean the same thing in every test, is recorded as
   future work for labelled data; it is not part of this study.

3. **A count-only block (replaces Amendment 1, change 2.5).** The set-level
   checks are evaluated in 16 scenarios that simulate arm counts only, 10,000
   sets of 20 experiments each. In every scenario, each experiment's total
   size is drawn from the exploratory split's distribution of total
   impressions per test.

   | Factor | Levels |
   |---|---|
   | Arms per experiment | always 2; drawn from the exploratory split's distribution of arms per test |
   | Mechanism | the 8 levels below |

   Mechanisms, applied to every experiment in the set unless stated:
   1. none (random equal assignment);
   2. fixed clumps of 2 users, each clump assigned to an arm at random;
   3. fixed clumps of 10 users;
   4. partial clumping: 10 of the 20 experiments in each set use clumps of 2,
      the rest none;
   5. time-block clumps: each experiment's users arrive in 1,000 consecutive
      blocks of equal size (at least 1 user), each block assigned to one arm
      at random, so clumps grow with traffic;
   6. steady loss: each user of one arm is lost with probability 0.01 (the
      treatment arm with 2 arms; a randomly chosen arm otherwise);
   7. unequal intended shares: one arm's intended share is 10% larger than
      each other arm's (52.4% to 47.6% with two arms), analysed against equal
      shares;
   8. one broken experiment: one experiment per set uses clumps of 10, the
      rest none.

   The firing rate of each check is reported for every mechanism, with its
   MCSE: at most 0.005 at 10,000 sets, 0.0010 for a rate of 0.01 and 0.0008
   for a rate of 0.0059.

   **Pass rule.** The null cells are mechanism 1 at both arm settings. Each
   check passes a null cell if its false-alarm rate lies within z × MCSE of its
   nominal level (0.01 for pooled dispersion, 0.0059 for the count check), with
   z = 2.50, Bonferroni adjusted for 4 comparisons (2 cells × 2 checks). If a
   null cell fails, that check is not run on Upworthy until the cause is found
   and recorded in a further amendment.

   The count-dispersion sets inside the 270 two-arm scenarios, defined in
   Amendment 1, are dropped. The correlation block keeps clumps of 10 to
   measure the harm of outcome correlation (Aim 3).

4. **Numbering and seeds (extends Amendment 1, change 9).** The count-only
   block is scenarios 271–286, with the arm setting varying slowest and the
   mechanism fastest, in the order listed. Seeds come from
   `SeedSequence(20261215).spawn(286)`, created fresh in every run; scenario k
   uses child k − 1. A child's stream depends only on its index, so scenarios
   1–270 keep exactly the streams they had under Amendment 1.

5. **SRM false alarms (clarifies Aim 2).** Clumped assignment also raises the
   per-experiment SRM statistic. The SRM check's false-alarm rate is
   therefore measured only in scenarios with m = 1 and λ = 0. Its firing rate
   in the correlation block is reported as its response to clumping.

6. **Applying the checks to Upworthy.** The rules for forming sets are fixed
   here, before any set-level statistic is computed on Upworthy:
   1. Order tests by their creation timestamp; break ties by test identifier,
      ascending.
   2. Divide them into three segments: before, inside and after the authors'
      flagged window.
   3. Within each segment, after the exclusions in change 1, form consecutive,
      non-overlapping sets of 20. A set never crosses a segment boundary. An
      incomplete final set in a segment is dropped, and its size is reported.
   4. For each segment, report the share of sets flagged by each check, with
      a binomial 95% interval, and φ over all the segment's tests, with a 95%
      interval from resampling sets. φ over a whole segment is an estimate,
      not a test: with thousands of degrees of freedom, even φ = 1.03 would
      be "significant".
   5. The inside-window segment is a **positive control**, not evidence: the
      window was found by looking for imbalance. The open question is whether
      the segments before and after the window show excess dispersion.

   > **Clarified (Amendment 3, changes 1, 2 and 3):** the creation timestamp,
   > the segment boundaries, missing timestamps and the tests that φ covers
   > are defined there.
   >
   > **Clarified (Amendment 4, changes 1 to 5):** both intervals, a sensitivity
   > interval for clustering in time, the resampling seeds and the treatment of
   > segments with few or no complete sets are defined there.
   >
   > **Amended (Amendment 7, change 1):** for the confirmatory split, the φ
   > intervals are also used to judge the size of an excess.

7. **Order of work.** Simulate the count-only block; check the pass rule;
   freeze the code with a git tag; run the checks once on the exploratory
   split; commit `docs/confirmatory_plan.md`; only then download the
   confirmatory split.

   > **Clarified (Amendment 5, changes 1, 2, 3 and 5):** the tag, what counts
   > as the one run, the data check, the per-set results and the code for the
   > confirmatory split are defined there.
   >
   > **Deviation (Amendment 6):** the confirmatory split was downloaded by
   > accident before this order allows, and deleted without being opened.

### Amendment 3 — 2026-12-25

**Reason.** Amendment 2, change 6 leaves some details of set formation open.
They are fixed here, before the set-formation code is written.

**Results and information known before this amendment.** Everything disclosed in
Amendment 2, and the count-only block results (`docs/count_block.md`): both
checks passed both null cells. In the exploratory split, no arm lacks a
`created_at`, and no test has arms both inside and outside the flagged window
(Day 11), so the "any arm" rule in change 2 cannot affect that split. The
exploratory file has no `problem` column; the project derives the window from
the authors' published dates. No set-level statistic has been computed on
Upworthy, and the confirmatory split has not been downloaded.

**Changes (all clarify Amendment 2, change 6).**

1. **Creation timestamp.** A test's creation timestamp is the earliest
   `created_at` among its arms. Ties are broken by test identifier, compared as
   text in Python's default string order. Tests with no `created_at` on any arm
   are excluded before segments are formed, and their number is reported.
2. **Segments.** The window runs from 2013-06-25 through 2014-01-10 inclusive,
   using the calendar date of `created_at` as stored, with no time zone
   conversion (the archive documents its time zone as unknown). A test is
   inside if any of its arms was created in the window. Otherwise it is before
   if its creation timestamp's date is earlier than 2013-06-25, and after if
   not. If the confirmatory file carries the archive's own `problem` flag,
   these dates still define the segments, and the number of tests on which the
   two disagree is reported.
3. **φ over a segment.** φ and its interval use only the tests in complete
   sets. Tests in a dropped final set are left out of both, and their number
   is reported.

### Amendment 4 — 2026-12-26

**Reason.** Amendment 2, change 6.4 asks for a binomial interval and a
resampling interval but does not define them, or say what to report for a
segment with few or no complete sets. These details are fixed here, before the
code that computes them is written.

**Results and information known before this amendment.** Everything disclosed in
Amendments 2 and 3. Synthetic scratch checks, using no Upworthy data, also
computed:

- the exact coverage of 95% intervals for a true flagged share of 0.0059 or
  0.01, with 20, 52, 95 and 190 sets: 11% to 85% for Wald, 89% to 98% for
  Wilson, and at least 98% for Clopper–Pearson;
- the coverage of the φ interval in change 2 (1,500 replications, MCSE at most
  1.3 percentage points): with 2, 3, 20 and 52 sets, 50%, 76%, 92% and 94%
  under random equal assignment, and 35%, 49%, 91% and 94% when a fifth of
  sets, scattered at random, have three times the dispersion;
- the same coverage when those bad sets come in runs of about 4 (1,500
  replications of 1,000 resamples, 40 to 190 sets): 58% to 64% for the φ
  interval in change 2, 73% to 83% for the sensitivity interval in change 3,
  and 62% to 67% for the Clopper–Pearson interval.

No sets have been formed and no set-level statistic has been computed on
Upworthy, and the confirmatory split has not been downloaded.

**Changes (all clarify Amendment 2, change 6.4).**

1. **Share of sets flagged.** The 95% interval is the exact Clopper–Pearson
   interval, with the segment's complete sets as the trials. It is chosen over
   Wilson because, for independent sets, its coverage never falls below 95%,
   and the shares of interest may be close to the nominal levels, where
   Wilson's can.
2. **φ over a segment.** The 95% interval is a percentile bootstrap over sets.
   Each of 10,000 resamples draws, with replacement, as many complete sets as
   the segment has, and recomputes φ = ΣXᵢ / Σdfᵢ over their tests. The
   interval is `numpy.quantile(phis, [0.025, 0.975], method="linear")`.
3. **Clustering in time.** Sets are formed in date order, and a fault that
   lasts for weeks affects neighbouring sets together. The intervals in changes
   1 and 2 treat sets as independent, so if dispersion is clustered in time,
   both are too narrow. As a sensitivity analysis, a second φ interval is
   always reported beside the first. It resamples runs of 4 consecutive sets:
   with S complete sets, each resample draws ⌈S/4⌉ starting sets with
   replacement, takes 4 consecutive sets from each, continuing from the last
   set to the first, and keeps the first S. Everything else is as in change 2.
   A wider second interval suggests clustering. It reduces the problem but does
   not remove it, and similar widths do not show that sets are independent.
   Under random equal assignment, sets are independent, so clustering affects
   how precisely an excess is measured, not the false-alarm rate of the checks.

   > **Amended (Amendment 5, change 4):** "A wider second interval suggests
   > clustering" is withdrawn, and the coverage of this interval is stated.
   >
   > **Amended (Amendment 7, changes 1 and 3):** for the confirmatory split, this
   > interval is part of the decision rule, and an interval from runs of 19 sets
   > is added.

4. **Seeds.** `SeedSequence(20261226).spawn(6)` is created fresh in every run
   and used with the PCG64 generator. The segments before, inside and after use
   children 0, 1 and 2 for the interval in change 2, and children 3, 4 and 5
   for the interval in change 3.

   > **Extended (Amendment 7, change 3):** the confirmatory run uses `spawn(9)`.
   > The first six children are the same.

5. **Segments with few sets.** The number of complete sets is always reported.
   With no complete set, both flagged shares, φ and all intervals are reported
   as NaN, meaning "not estimable", never as 0. With 1 to 19 complete sets, φ
   is reported but both of its intervals are NaN, because they are too narrow
   with so few sets. With 20 to 51 sets, the φ intervals are reported as
   approximate: for independent sets, the coverage of the interval in change 2
   was 91% to 92% at 20 sets and 94% at 52.

These rules apply to the exploratory and confirmatory splits. What counts as
confirming the open question is fixed separately, in
`docs/confirmatory_plan.md`.

### Amendment 5 — 2026-12-26

**Reason.** Audit 2, an independent review of commit cdd87aa, found no error in
the statistics. It did find that the run could use unverified data, could load
the library from another checkout, could be repeated, and would not save which
sets were flagged, and that one sentence in Amendment 4 was too strong. This
amendment is made before the fixes are written.

**Results and information known before this amendment.** Everything disclosed in
Amendments 2 to 4. The audit reproduced the count-only block with the plan's
seed. On synthetic data, the audit and a check of it also found:

- for the count check in scenario 282 (drawn arms, partial clumping), a rate of
  8.8% to 8.9% with 200,000 sets, and 8.8% from chi-square theory. The frozen
  run gave 9.6% with 10,000 sets, about 2.6 standard errors higher. The frozen
  result stands as reported; it is not a null cell, so the pass rule is not
  affected;
- with independent sets, the interval from runs of 4 sets was wider than the
  single-set interval in 37% to 38% of segments with 52 sets and 38% to 42% of
  segments with 95 sets;
- with independent sets, the coverage of the interval from runs of 4 was 87% at
  20 sets, 92% at 52 and 93% at 95.

No sets have been formed and no set-level statistic has been computed on
Upworthy, and the confirmatory split has not been downloaded.

**Changes.**

1. **One run (clarifies Amendment 2, change 7).** The exploratory run is made
   from the tag `setlevel-frozen-2`, created after the Audit 2 fixes are merged.
   1. The script stops before opening any data unless `setlevel-frozen-2` on
      GitHub marks the current commit and there are no uncommitted changes. It
      also stops if a report exists in the folder or in the git history of any
      branch, if the tag `setlevel-run-exploratory` exists locally or on
      GitHub, or if GitHub cannot be reached.
   2. Immediately before the first set-level statistic is computed, the script
      creates the annotated tag `setlevel-run-exploratory` on the current commit
      and pushes it. If the push fails, it deletes the local tag and stops.
   3. If the script stops before that tag is pushed, no set-level statistic has
      been computed. The cause is recorded in the devlog and the run may be
      started again; if the code has to change, it gets a new frozen tag.
   4. Once that tag is pushed, the run counts as made and is not repeated,
      whatever the result. If the script then fails before saving its results,
      the failure is recorded in the devlog, and a further amendment, stating
      what had been seen, is needed before anything else is computed.
2. **Data and code.** Before the run tag in change 1 is created, the script
   checks the raw file against the SHA-256 published by OSF, which is recorded in
   `scripts/download_upworthy.py`. It then rebuilds the dbt models from that
   file into a new, empty DuckDB file and reads only that file, so tables left
   by earlier models cannot be used. It stops if the hash differs, if any dbt
   test fails, or if `experimentguard` was not imported from the `src/` folder
   of the same checkout. The hash is recorded in the report.
3. **Per-set results.** The run saves one row per complete set: its segment and
   position, the first and last creation timestamps, ΣXᵢ, Σdfᵢ, φ, both checks'
   decisions, the pooled p-value and the number of tests with p < 0.5. No
   analysis of these rows is planned. Any pattern found in them is reported as
   exploratory.

   > **Amended (Amendment 7, change 2):** for the confirmatory split, the analyses
   > listed in `docs/confirmatory_plan.md` are planned.

4. **Reading the intervals (amends Amendment 4, changes 3 and 5).** The sentence
   "A wider second interval suggests clustering" is withdrawn, because the second
   interval is often wider when sets are independent. The two φ intervals are
   reported side by side, and their widths are not used as evidence for or
   against clustering. With 20 to 51 sets, both are reported as approximate. The
   report gives the coverage of the interval from runs of 4 for independent sets
   (87% at 20 sets, 92% at 52 and 93% at 95), because it stays somewhat too
   narrow above 51 sets as well. The report also states that the flagged-share
   interval assumes independent sets and is too narrow if bad sets cluster in
   time.
5. **Confirmatory split.** Some parts are not needed for the exploratory split
   and are not implemented yet:
   - excluding and counting tests with no `created_at` (Amendment 3, change 1),
     which the dbt tests currently stop;
   - counting disagreements with the archive's `problem` flag (Amendment 3,
     change 2);
   - the settings that are fixed to the exploratory split: the expected counts,
     the raw file and its hash, the run tag, and the report's title and path.

   The expected counts are the published ones, 22,743 tests and 105,551 arms.
   The archive publishes no count of flagged tests for each split, so that
   number is reported, not checked. These parts are implemented, tested on
   synthetic data, reviewed and tagged before the confirmatory split is
   downloaded.

### Amendment 6 — 2026-12-27

**Reason.** The confirmatory split was downloaded by accident before Amendment 2,
change 7 allows. This amendment records what happened. It is made before the
exploratory run.

**What happened.** On 2026-12-27 at 17:14 (US Eastern time), while the published
hash of the exploratory file was being checked, the "Download As Zip" button on
OSF downloaded the whole archive, including the confirmatory and holdout splits,
and the archive was unzipped. The names, sizes and dates of the files were seen.
Neither split was opened, and no part of their contents was viewed or read by any
script. The only file read was the exploratory one, to compute its SHA-256, which
matched. The archive and the unzipped folder were permanently deleted at 17:23.
The folder was not backed up or synced.

**Results and information known before this amendment.** Everything disclosed in
Amendments 2 to 5, and the auditor's check of the Audit 2 fixes
(`docs/audits/ExperimentGuard-audit-2-check.md`). On synthetic data with a fifth
of sets bad, that check and a repeat of it found that the Clopper–Pearson
interval covers 37% to 40% when bad sets come in runs of about 10. The repeat
also found 23% to 29% for runs of about 20. No sets have been formed and no
set-level statistic has been computed on Upworthy.

**Changes.**

1. **Deviation.** The download broke the order of work in Amendment 2, change 7.
   Because nothing in either split was seen, no rule, threshold or analysis in
   this plan changes. The statements in Amendments 2 to 5 that the confirmatory
   split had not been downloaded were true when they were written.
2. **Before the next download.** The conditions in Amendment 2, change 7 and
   Amendment 5, change 5 still apply. The confirmatory file is then downloaded
   alone, from its own link, never as part of the whole archive. The holdout
   split is not used in this study.
3. **Frozen tag.** `setlevel-frozen-2` marks a commit that includes this
   amendment. Its `src/`, `scripts/`, `transform/` and `tests/` folders are
   identical to those the auditor checked at `audit-2-fixed-2`, unless that check
   requires a further fix.

### Amendment 7 — 2026-12-28

**Reason.** `docs/confirmatory_plan.md` fixes what counts as confirming the excess
dispersion outside the window. Reviews of its draft by two AI models found that the
draft used φ in ways that Amendments 2 and 4 do not allow, and planned analyses
that Amendment 5 does not mention. This amendment records those departures. It is
made before the code for the confirmatory split is written.

**Results and information known before this amendment.** The exploratory set-level
results (`docs/upworthy_set_level.md`) and their interpretation, including
exploratory analyses (`docs/upworthy_exploratory.md`). The decision rule was
therefore chosen after seeing the exploratory results. Scratch simulations used
made-up sets, the exploratory test sizes and the exploratory set results. They
found that:

- the draft rule, which also required both φ lower bounds to be above 1, found an
  excess in 45% of segments of 80 sets with 8 bad sets in a row (φ = 3), and in 48%
  of segments of 812 sets with 12. Using the share of flagged sets alone, these
  became 100% and 96%, and false alarms stayed below 1%;
- the behaviour of the final rule is as shown in section 4 of the confirmatory
  plan.

The confirmatory split has not been opened. Its accidental download is described in
Amendment 6.

**Changes (for the confirmatory split only).**

1. **φ and the size of an excess (amends Amendment 2, change 6.4 and Amendment 4,
   change 3).** Whether there is more dispersion than chance is decided by the share
   of sets flagged by pooled dispersion, and never by φ. Both φ intervals, from
   single sets and from runs of 4, are then compared with 1.10 to judge whether an
   excess is large. The interval from runs of 4 is therefore part of the decision
   rule, and not only a sensitivity analysis.
2. **Planned analyses of the per-set rows (amends Amendment 5, change 3).** The
   analyses in sections 5 and 6 of the confirmatory plan are planned. They are the
   extreme sets, the results without the worst 1% of sets, the results without sets
   near the window, and the sets on the dates of exploratory set 26. Any other
   pattern found in the rows is exploratory.
3. **Longer runs (extends Amendment 4, changes 3 and 4).** In a segment with at
   least 380 complete sets, a third φ interval resamples runs of 19 consecutive
   sets, with everything else as in Amendment 4, change 3. It is descriptive. The
   seeds come from `SeedSequence(20261226).spawn(9)`. Children 0 to 5 are used as
   before, and children 6, 7 and 8 are used for this interval in the segments
   before, inside and after.
4. **Code (extends Amendment 5, change 5).** The decision rule and the results in
   sections 5 and 6 of the confirmatory plan are implemented, tested on synthetic
   data, reviewed and tagged before the confirmatory split is downloaded.

### Amendment 8 — 2026-12-29

**Reason.** The simulator needs to plant duplicate events, so that the tests and the
demo can show what `duplicate_event_check` finds. This plan says that event-level logs
get their own plan before their simulation code is written. This amendment is that
plan. It is made before that code exists.

**Results and information known before this amendment.** None from simulated event
logs. The library's checks for duplicate assignments, orphan events and duplicate
events exist and have unit tests.

**Changes.**

1. **A conversion log.** The simulator may turn the totals of one simulated experiment
   into a list of conversion ids for each arm. Each conversion has its own id. With
   probability d, independently, a conversion is logged a second time with the same id.
   The same d applies to both arms, and d = 0 is the healthy case.
2. **Use.** The log is used only in tests and in the demo. It is not a factor in the
   simulation study, and the 243 original scenarios and the later blocks do not change.
3. **No rates.** With its default settings, `duplicate_event_check` flags every log
   that contains a repeated id, and no log without one. Its detection and false-alarm
   rates are therefore known from its definition, and a simulation would not add
   anything. If rates are ever needed, for example for a check that works without event
   ids, they get their own plan first.
4. **Allocation error in the simulator.** `simulate_binary_experiment` gains the
   allocation error λ exactly as defined in Amendment 1, change 1: the number of lost
   treatment users is Binomial(N_T, λ), drawn only from non-converters. If there are
   fewer non-converters than that, all of them are lost.

### Amendment 9 — 2026-12-29

**Reason.** The second ADEMP plan, [ademp2.md](ademp2.md), is now written. It departs in
two ways from what this plan said about it. This amendment also records results that no
earlier amendment listed. It is made before any pilot or main simulation runs.

**Results and information known before this amendment.**

- **Peeking (Day 17, `docs/peeking.md`).** With a 10% conversion rate and 20,000 users
  per arm, the false-positive rate was 5.09%, 14.04%, 19.32% and 24.83% for 1, 5, 10 and
  20 looks. The peeking block of this study also uses 5 and 20 looks, with other sample
  sizes and rates. Those levels were fixed on 2026-12-15 and do not change.
- **Unit tests of the simulator.** They check, for single clean settings, that A/A tests
  reject about 5% of the time and that power is close to the formula. One test checks
  that a single experiment with 5% of treatment users lost is flagged by the SRM check.
- **Results for the methods in the second plan** are listed in that plan.

**Changes.**

1. **Realistic effects (amends Amendment 1, change 10).** The second plan uses fixed
   effects in its 26 scenarios, because the Upworthy empirical-Bayes step comes after
   most of its runs. One later relative-lift scenario uses effects from that step.
2. **Checks without a simulation plan (amends "Out of scope for this study").** This plan
   said that the multiple testing check and the duplicate and missing events checks
   would get their own ADEMP plan. They do not get a simulation study. The multiple testing rule was fixed in
   the DEVLOG before the analysis and checked on shuffled Upworthy clicks
   (`docs/multiple_testing.md`). What this plan called the duplicate and missing events
   checks became `duplicate_assignment_check`, `orphan_event_check` and
   `duplicate_event_check`. An orphan event is one without an assignment. The library
   has no check for events that were never logged, because finding them needs a second
   source of data. These checks follow exact rules, so
   they have unit tests and no rates (Amendment 8, change 3).

The 270 scenarios and the count-only block of this study do not change.

### Amendment 10 — 2026-12-30

**Reason.** Amendment 1 (changes 1, 2 and 6) assigns whole clusters to an arm and
loses users as they enrol, but does not say whether a cluster enrols at one look or
is split across looks. The plan also leaves open what the checks read when a test
stops early, what is kept about the looks, and the order of random draws. This
amendment settles these. It is made after simulation code existed and before any
pilot or main run of scenarios 1–270. The count-only block (scenarios 271–286) has
had its frozen run.

**Results seen before this amendment.** Some performance results bearing on
scenarios 1–270 have been seen:

- SRM rates that Audit 1 estimated at the settings of some core and SRM scenarios,
  listed in Amendment 1;
- SRM behaviour under clumps of 10 in a reviewer's simulation, listed in Amendment 2;
- A/A peeking rates and the simulator's unit tests, listed in Amendment 9;
- the count-only block's results (scenarios 271–286).

The runner's test and smoke runs on scenario settings used seed 1 and reported no
performance rates.

**Changes.**

1. **Look timing (both blocks with K > 1; restates the note under "How each failure
   is generated").** Look t of K comes after 2n·t/K users have enrolled in total,
   counted before any loss.

2. **Cluster enrolment (combined block).** A whole cluster of m = 10 users enrols at
   one look. Each look enrols c = 2n/(mK) clusters, which is 40, 400 or 4,000 for
   n = 1,000, 10,000 or 100,000 with K = 5. The code raises an error if c is not a
   whole number. The design effect 1 + (m − 1)ρ is defined before loss. After loss,
   treatment clusters have unequal sizes.

3. **Steps at each look (combined block).**
   1. Each newly enrolled cluster is assigned to treatment independently with
      probability 0.5, and to control otherwise.
   2. For each newly enrolled cluster, q is drawn once from
      Beta(p(1 − ρ)/ρ, (1 − p)(1 − ρ)/ρ), where p is p₀ in control and p₁ = p₀ + θ
      in treatment, and its conversions are drawn from Binomial(m, q).
   3. Each newly enrolled treatment non-converter is lost independently with
      probability λ / (1 − p₁), without regard to cluster. The expected number lost
      is λ times the treatment users enrolled. At ρ = 0 the number lost has the same
      distribution as in the SRM block, but here it depends on the conversions: more
      converters mean fewer expected losses.

4. **Draw order (K > 1).** Replications are drawn one at a time, and looks in order
   within a replication. All K looks are drawn, then the stopping look is found.
   - Peeking block, each look: treatment users from Binomial(2n/K, 0.5), then control
     conversions, then treatment conversions.
   - Combined block, each look: treatment clusters from Binomial(c, 0.5); q and then
     conversions for the control clusters; q and then conversions for the treatment
     clusters; then the number lost, from Binomial(treatment non-converters,
     λ / (1 − p₁)).

   Scenarios with K = 1 keep their existing draws.

5. **Stopping and reporting (K > 1).** The stopping look is the first with p < 0.05
   in the naive analysis, or look K if there is none. The stored counts, estimate,
   standard error, interval, p-value and SRM decision use the cumulative data at
   that look, without the lost users. Later looks are discarded. An SRM flag does not
   stop the experiment.

6. **Peeking check.** It reads the planned number of looks, K, wherever the
   replication stops, so it flags every replication with K > 1.

7. **SRM rates (K > 1).** In the peeking block, the SRM false-alarm rate is taken at
   the stopping look and reported for K = 5 and K = 20 apart from the K = 1 cells. In
   the combined block, the SRM rate is reported as a firing rate, neither detection
   nor false alarm, because clumping and loss both raise it.

8. **Non-finite analyses (clarifies Amendment 1, change 8).** Each replication stores
   the stopping look and the number of looks, up to and including it, with a
   non-finite p-value. A zero standard error gives a non-finite p-value, and its
   interval counts as missing, so as not covering θ, in every scenario.

**Notes and status.** Pointer notes are added under "How each failure is generated",
"Methods", "Performance measures", "Reproducibility and seeds" and Amendment 1,
change 8. The status list at the top of this plan and the
amendment count in the README are updated.

### Amendment 11 — 2026-12-31

**Reason.** The plan specifies that the timing pilot runs 100 replications per
scenario solely to measure run time, and that its performance numbers are neither
inspected nor reported. It leaves open the pilot's master seed, how the pilot is
run, what is timed and kept, how its results file is disposed of, and how the main
run is split across processes. This amendment settles those details. It is made
after simulation and runner code existed and before any pilot or main run of
scenarios 1–270. The count-only block (scenarios 271–286) has had its frozen run.

**Results seen before this amendment.** Some performance results bearing on
scenarios 1–270 have been seen, as listed in Amendment 10 (Audit 1's estimated SRM
rates, the reviewer's clumps-of-10 SRM simulation, the A/A peeking rates and
simulator unit tests, and the count-only block's results). No test or smoke run
since Amendment 10 reported a performance rate for scenarios 1–270. Runs of grid
scenarios through the runner used seed 1; simulator unit tests used other fixed
seeds, none of them a seed reserved by either plan.

**Changes.**

1. **Seed and stream layout.** The timing pilot uses master seed `20270101`
   (unused elsewhere in the repository) with the same stream layout as the main
   study: scenario k uses child k − 1 of `SeedSequence(20270101).spawn(270)`.
2. **Scenarios and run.** The pilot runs all 270 scenarios (1–270) at 100
   replications each, in a single process, from a clean commit on main.
3. **What is timed.** The pilot records wall-clock time per scenario, including
   the DuckDB database inserts.
4. **What is kept.** Only the per-scenario wall times, the git commit, and the
   machine details (hardware, OS, and Python, NumPy, SciPy and DuckDB versions)
   are retained.
5. **Results file disposal.** The pilot's DuckDB results file is deleted once
   timing finishes, without querying any result or analysis columns.
6. **Splitting the main run.** The estimated main-run time is 80 times the total
   pilot time (8,000 replications against 100). If it exceeds 24 hours, the main
   run is split by scenario across processes, as the plan specifies, with each
   process writing its own results file.

> **Amended (Amendment 12, changes 1 to 9):** changes 3 and 4 are replaced,
> changes 1, 5 and 6 are clarified or amended, and the statement about unit-test
> seeds is corrected.

**Notes and status.** Pointer notes are added under "Reproducibility and seeds"
and "Compute". The status list at the top of this plan and the amendment count in
the README are updated.

### Amendment 12 — 2026-12-31

**Reason.** Two reviews of Amendment 11, made after it was merged, found that it
does not define the timed interval, that times kept per scenario would hint at how
early experiments stop, and that it has no rule for interrupted or repeated pilots.
This amendment settles these. It is made before any pilot code and before any pilot
or main run of scenarios 1–270.

**Results seen before this amendment.** As listed in Amendment 11. The two reviews
ran no scenario and reported no performance rates.

**Changes.**

1. **What is timed (replaces Amendment 11, change 3).** One wall-clock timer runs
   around a single call of the runner on all 270 scenarios and an empty results
   file. It starts just before the call and stops when the call returns, so it
   includes creating the file, simulation, analysis, inserts, commits and closing.
   No time is recorded for any single scenario, and progress output is not logged.

2. **What is kept (replaces Amendment 11, change 4).** The DEVLOG records the date,
   the total time, the estimated main-run time, the decision on splitting, the git
   commit, the CPU model, number of logical cores and memory, the operating system,
   and the Python, NumPy, SciPy and DuckDB versions.

3. **The estimate (clarifies Amendment 11, change 6).** 80 times the pilot time is a
   rough guide. It counts costs paid once per scenario 80 times, and it does not
   allow for a machine slowing down during a long run. The 24-hour rule is unchanged.

4. **Conditions.** The pilot and the main run use the same machine, on mains power,
   with sleep turned off and no other heavy work. The pilot is repeated if the
   machine, the simulator, the analysis code or the storage code changes before the
   main run. Turning on the main run is not such a change.

   > **Amended (Amendment 14, changes 13 and 14):** pilots after the main run has
   > started, and what "analysis code" means.

   > **Amended (Amendment 15, change 6):** a change of Python or package versions
   > also repeats the pilot.

5. **Failed and repeated pilots.** A pilot is valid only if one call completes all
   270 scenarios. After any other outcome the pilot starts again from an empty file.
   A valid pilot is repeated only for a change named in change 4, and the latest
   valid pilot is used. The DEVLOG records every attempt and why it was made.

6. **Results file (clarifies Amendment 11, change 5).** The pilot writes to
   `data/derived/simulation_pilot.duckdb`, never to the main run's file. After every
   attempt, the file and any `.wal` file beside it are deleted without querying them.

7. **Splitting (clarifies Amendment 11, change 6).** The main run is split only if
   the estimate exceeds 24 hours. The number of processes, the assignment of
   scenarios, the file names and the check that scenarios 1–270 appear exactly once
   are then fixed in a further amendment before the main run.

8. **Pilot seed (amends Amendment 11, change 1).** Seed `20270101` is reserved: it is
   never used in a test or trial run. Scenario k uses child k − 1; spawning 270 or
   286 children gives these scenarios the same streams.

9. **Correction.** Amendment 11 says that simulator unit tests used "other" fixed
   seeds than the runner. Some also used seed 1. No test drew from a reserved seed.

**Notes and status.** Pointer notes are added under "Pre-registration and
amendments" and "Compute", and in Amendment 11. The status list at the top of this
plan and the amendment count in the README are updated.

### Amendment 13 — 2027-01-01

**Reason.** Amendment 1, change 3, sets a pass rule in units of the Monte Carlo
standard error (MCSE) without saying whether the MCSE is taken at the nominal
level or at the estimate, and the two can disagree near a limit. The plan points
both ways: the Performance measures table takes the MCSE at the estimate, while
the table of achieved MCSEs quotes it at the nominal level. This amendment takes
the nominal level, because the rule asks whether a result is compatible with a
true rate of exactly 0.05 or 0.95, and because this fixes the limits in advance.
The coverage rule of the second plan (docs/ademp2.md) already does the same.
Compared with the estimate, the nominal level is stricter on type I error above
0.05 and on coverage below 0.95, and slightly more lenient in the other
direction.

**Results seen before this amendment.** As listed in Amendments 11 and 12. These
include the count-only block, whose null cells were judged by a similar rule. No
test, smoke run or review since Amendment 12 has reported a performance rate for
scenarios 1–270. This amendment is made after simulation, runner and analysis
code existed, before any code that applies this rule, and before any pilot or
main run of scenarios 1–270.

**Changes.**

1. **MCSE in the pass rule (settles Amendment 1, change 3).** The MCSE is taken
   at the nominal level: √(0.05 × 0.95 / n_sim). z is exactly 2.77 or 3.11, as
   written in Amendment 1, and the MCSE is not rounded. At n_sim = 8,000 it is
   0.0024367 for both measures. A core null cell passes if 347 to 453 of its
   8,000 replications reject H₀ (limits 0.04325 and 0.05675). A core cell's
   coverage passes if 7,540 to 7,660 of its 8,000 intervals contain θ (limits
   0.94242 and 0.95758). The counts decide; the limits are rounded for display.

2. **Denominator.** n_sim is all 8,000 replications. Those with a non-finite
   analysis stay in it and count as no rejection and as not covering θ
   (Amendment 1, change 8).

3. **Two verdicts in null cells.** The type I error and coverage rules give
   separate verdicts, and both are reported. In a null cell they use the same
   information with different limits, so they can disagree.

4. **Scope.** This rule applies to the naive analysis in the core block
   (Amendment 1, changes 3 and 5). The pooled z-test's type I error is reported
   with its MCSE and has no pass or fail verdict. The MCSE reported beside every
   estimate is still computed as in the Performance measures table.

5. **The count-only rule.** The pass rule of Amendment 2, change 3, has the same
   gap. The frozen count-only run took the MCSE at the nominal level, and both
   checks pass both null cells under either reading. This amendment does not
   change that rule or its result.

**Notes and status.** Pointer notes are added under "Performance measures" and
Amendment 1, change 3. The status list at the top of this plan and the amendment
count in the README are updated.

### Amendment 14 — 2027-01-01

**Reason.** Audit 3, an independent AI review of commit 366863c
(docs/audits/ExperimentGuard-audit-3.md), found that the plan says what happens
to an interrupted or repeated pilot but not to the main run, and that "analysis
code" in Amendment 12, change 4, is unclear. An AI review of a draft of this
amendment added further cases. This amendment settles them. It is made before
any pilot or main run of scenarios 1–270.

**Results seen before this amendment.** As listed in Amendments 11 to 13. The
Audit 3 report states that it computed no performance rate and drew from no
reserved seed. Its own checks used off-grid settings or made-up rows, and it ran
the test suite, which runs some grid scenarios with seed 1. No test, smoke run
or review since Amendment 13 has reported a performance rate for scenarios
1–270. This amendment is made after the simulation, runner and summary code
existed, including the code that applies Amendment 13.

**Changes.**

1. **Scope.** Changes 2 to 11 apply to anything that can alter a stored value:
   the runner and its constants, `load_grid`, `config/grid.yaml`, the library
   code they call and the locked package versions.

2. **What a bug is.** A bug is code that fails with an error or does not do what
   this plan says. An unexpected result, a failed pass rule or a slow run is not
   a bug. A bug is shown by a test, using an unreserved seed, that fails before
   the fix and passes after it. Every bug that could change a stored value is
   fixed and leads to a full rerun, whichever way it moves the results.

3. **Code change during or after the run.** A dated amendment is merged before
   the new code runs. It says how the problem was found, what had been seen at
   that moment and what changes. Between the two run commits, code that can alter
   a stored value changes only as the amendment describes. Any other change of
   method is reported as exploratory and does not replace the planned result.

4. **Resuming.** A main run that stops is resumed into the same file, from the
   same commit, on the same machine and with the same versions, without an
   amendment. The run has its own clone. Until it completes or is abandoned,
   nothing is edited, committed or pulled there; DEVLOG entries and amendments
   are written in another clone. The run's commit must be on GitHub's main, but
   need not be its newest commit.

   > **Amended (Amendment 15, change 2):** a run that cannot be completed from its
   > own commit is abandoned, whatever the cause.

5. **Changed environment or damaged file.** Changed versions are restored before
   resuming. An operating system update does not prevent a resume. If the machine
   or the versions cannot be restored, or the file cannot be read, the run is
   abandoned, a dated amendment says why, and changes 7 to 9 apply. The DEVLOG
   notes the machine, the operating system and the Python, NumPy, SciPy and
   DuckDB versions at every start and resume.

   > **Extended (Amendment 15, change 3):** a file that can be read but is
   > inconsistent counts as damaged.

6. **Run tags.** Before each new run, an annotated tag `simulation-main-run-N` is
   pushed on its commit. N counts every run started, including abandoned ones. A
   resume gets no new tag, and a run tag is never moved or deleted.

7. **Old results are kept.** An earlier results file and any `.wal` file beside
   it are renamed together, keeping their endings, and never deleted or
   overwritten. A second copy is kept outside the project folder. The DEVLOG
   records the name, git commit and SHA-256 of each.

8. **Full rerun.** All 270 scenarios are rerun into an empty file, with the
   master seed, stream layout and replications fixed in this plan.

9. **Which results stand.** The latest complete run gives the study's results.
   Every earlier run is reported beside it, whether or not anyone had seen it:
   for each scenario it completed, every measure or verdict that differs is shown
   with both values. On the same machine and versions, scenarios that the change
   could not affect must match exactly. Any mismatch is explained.

10. **No early reading.** No value in the replications table is read until all
    270 scenarios are stored and the file's SHA-256 is in the DEVLOG. Results
    count as seen once any person or AI assistant has been shown or told any
    value from that table, or anything computed from it, including in an error
    message. Running the summary script counts. Progress messages, row counts,
    file sizes and the scenarios and run_info tables do not. In doubt, results
    count as seen.

    > **Amended (Amendment 15, change 1):** when an earlier run's file may be read,
    > and what is reported if it cannot be.

11. **Reproducing a failure.** If a failure of the main run cannot be reproduced
    otherwise, the failing replication may be regenerated with the main seed.
    Only the error and its inputs are shown, nothing is stored, and the amendment
    of change 3 says that this was done. This is the only use of the main seed
    outside the main run.

    > **Amended (Amendment 15, change 5):** the wording about the main seed.

12. **Bugs in the summary code only.** These need no rerun. The code is fixed and
    the summary is regenerated from the stored file. The earlier
    `performance.csv` is committed first. Each version is reported with the
    commit of the summary code and the SHA-256 of its results file. Every such
    fix is recorded in the DEVLOG. If the earlier summary had been seen, a dated
    amendment describes the fix and both versions are reported.

    > **Extended (Amendment 15, change 4):** failed and partial summary attempts.

13. **Pilots and split runs (amends Amendment 12, change 4).** Once the main run
    has started, a code change needs no new pilot, but a new machine does. If the
    run is split, these rules cover all its files together. A rerun replaces
    every file, files from different commits are never combined, and a run that
    started unsplit is not split later.

14. **Analysis code (clarifies Amendment 12, change 4).** "Analysis code" means
    `two_proportion_ztest`, `srm_check`, `peeking_check` and the code they call.

15. **Published results and shared code.** A published result is corrected with a
    dated note and is never silently replaced. The amendment of change 3 lists
    every other result that uses the faulty code; each follows its own rules.

**Notes and status.** Pointer notes are added under "Compute", "Reproducibility
and seeds" and Amendment 12, change 4. The status list at the top of this plan
and the amendment count in the README are updated.

### Amendment 15 — 2027-01-02

**Reason.** Three AI reviews of commit 903d248
(docs/audits/ExperimentGuard-audit-3-recheck.md) found cases that Amendment 14
does not settle: when an abandoned run's file may be read, a failure whose fix
cannot change a stored value, a summary that fails, and a results file that can be
read but is inconsistent. One of the three was made in the same chat as Audit 3,
so it is not an independent opinion. This amendment settles these cases. It is
made before any pilot or main run of scenarios 1–270.

**Results seen before this amendment.** As listed in Amendments 11 to 14. The
three reviews state that they computed no performance rate for scenarios 1–270
and drew from no reserved seed. Their checks used off-grid settings or made-up
rows, and the test suite, which runs some grid scenarios with seed 1.

**Changes.**

1. **Reading earlier runs (amends Amendment 14, changes 9 and 10).** Change 10
   applies to the current run. An abandoned run's file is read only after a later
   run has all 270 scenarios stored and its SHA-256 is in the DEVLOG. A completed
   scenario of the earlier run is one stored in the scenarios table with all its
   replications, and only completed scenarios are compared. Any reading or
   recovery is done on a copy of the file and its `.wal` file, never on the kept
   originals. Results that cannot be recovered are reported as unavailable, with
   the reason. If no later run completes, that is reported, and the earlier files
   are read only under a further dated amendment.

2. **A run keeps its commit (amends Amendment 14, changes 2 and 4).** A run is
   resumed only from its own commit. If it cannot be completed from that commit,
   whatever the cause, it is abandoned and changes 3 and 6 to 10 of Amendment 14
   apply, even if the fix cannot change a stored value. A temporary outage, such
   as GitHub being unreachable, only delays the resume. Bugs in the summary code
   alone are still handled by change 12 of Amendment 14.

3. **Inconsistent files (extends Amendment 14, change 5).** Before each resume and
   before the summary, every stored scenario must have replications 1 to 8,000,
   each once, and no replication may belong to a scenario that is not stored. A
   file that fails this is treated as one that cannot be read: it is not repaired
   or edited, and the run is abandoned. This check reads only the scenarios table,
   row counts and the `scenario_id` and `rep` columns, which do not count as
   results.

4. **Summary attempts (extends Amendment 14, change 12).** A complete
   `performance.csv` is committed before the summary code is corrected. A partial
   file is committed unchanged, under a name that marks it as incomplete. If an
   attempt writes no file, the DEVLOG records the summary code's commit, the
   results file's SHA-256 and the error. If an attempt showed no value from the
   replications table or computed from it, there is no earlier summary to report
   and no amendment is needed for it.

5. **The main seed (amends Amendment 14, change 11).** For scenarios 1–270,
   reproducing a failure is the only use of the main seed outside the main run.
   The count-only block (scenarios 271–286) used the same seed earlier.
   Regenerating one replication also redraws the earlier ones of its scenario.
   They are neither shown nor stored.

6. **Versions and the pilot (amends Amendment 12, change 4).** The pilot is also
   repeated if the Python version, or the locked version of a package that the
   runner or the library imports, changes before the main run.

7. **Starting and resuming a run.** A run starts in a new clone made from the
   GitHub repository's address, and resumes in that clone. Every start and resume
   uses `uv run --locked` with a new, empty Python bytecode cache folder. Console
   output is saved, if at all, outside the clone. The CPU model name and the
   memory are noted by hand.

**Notes and status.** Pointer notes are added under Amendment 12, change 4, and in
Amendment 14. The status list at the top of this plan and the amendment count in
the README are updated.
