# Simulation study plan (ADEMP)

**Status:** plan only. Written on 2026-12-15, before any simulation code exists and
before any results have been seen.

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

**Out of scope for this study:** the multiple testing check and the duplicate
and missing events checks. They need a different data-generating mechanism
(many metrics or variants per experiment, and event-level logs), and will get
their own ADEMP plan, added as an amendment or a separate document before their
simulation code is written.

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

## Estimands and targets

| Target | Definition | Used for |
|---|---|---|
| θ | True absolute difference in conversion rate, p₁ − p₀, over the whole randomized population (intention to treat, including any users later lost) | Bias, empirical SE, coverage |
| H₀: θ = 0 | Null hypothesis of no effect, true when θ = 0 | Type I error (θ = 0) and power (θ ≠ 0) |
| Failure present | Whether the scenario has the failure a check targets (λ > 0, K > 1 or ρ > 0) | Detection rate (present) and false alarm rate (absent) |

θ is defined on the randomized population on purpose: when users are lost
selectively, the naive estimate targets a different quantity, and that gap is
the bias the SRM check is meant to warn about.

## Methods

All methods are applied to the same simulated data set within each
replication, so comparisons between methods use common random numbers.

**Effect estimation and testing**

| Method | Description |
|---|---|
| Naive analysis | Difference in observed proportions, Wald (unpooled) standard error, two-sided z-test at α = 0.05, 95% Wald confidence interval. Applied at the final look, or at the stopping look when K > 1. |
| Cluster-robust analysis | Same estimator with a cluster-robust (CR1) standard error over clusters. Evaluated in all scenarios, since it should match the naive analysis when ρ = 0. |
| Alpha-spending analysis | Lan–DeMets O'Brien–Fleming-type alpha spending over the K looks, overall α = 0.05. Evaluated when K > 1. |

**Validity checks**

| Check | Test | Flags when |
|---|---|---|
| SRM | Chi-square goodness of fit of observed arm counts against the intended 50/50 split | p < 0.001 |
| Correlated assignment | One-way ANOVA F-test of between-cluster variance in conversion (H₀: ρ = 0), using the cluster identifier | p < 0.01 |
| Peeking | Reads the recorded analysis looks; flags more than one uncorrected look | K > 1 and no correction |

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

## Amendments

None yet.
