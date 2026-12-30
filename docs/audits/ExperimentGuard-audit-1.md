> Note added 2026-12-29: this audit was carried out by Claude. The text below is unchanged.

# ExperimentGuard audit

Dec 26, 2026 · @Josue

## Summary

The audit found one critical, eight important and nine minor issues. Almost every formula and number checks out. The problems are in the study plan’s design, a few API defaults and gaps in the tests.

**Scope.** The audit covered commit `e691641` of [experiment-guard](https://github.com/JosueFC/experiment-guard), as of 2026-12-21: all nine source files, ten test files, `docs/ademp.md`, `DEVLOG.md` and the Scope of Work. The suite was rerun (228 passed, 99% line coverage), the plan’s numbers were recomputed and the z-test’s results were enumerated exactly. Five bugs were planted in a scratch copy to see which ones the tests catch.

The Scope of Work is not in the repo, so its line numbers refer to the copy shared for the audit. `main` has since moved to `e4f4c34`. Commits #17 to #20 amend the plan and address findings, and this record does not re-verify them.

**Checked and correct**

- The effect-size table in the plan, the replication-count arithmetic, the compute totals, the design effects and the Beta parameters.
- Day 9’s sample size of 3,841 and its variants, and Day 10’s ±2 MCSE bands.
- The Welch degrees of freedom and every reference test against SciPy and statsmodels.
- The plan’s timestamp: it was committed at 14:06 on Dec 15, before the z-test (19:49) and five days before `simulate.py`, so the pre-registration holds.

## Critical

### 1. The SRM check can’t produce a detection or false-alarm rate under the planned data generation

Where: `docs/ademp.md:103–111, 176, 237`; `simulate.py:78–79, 89–90`.

- **Why it matters:** Each arm has exactly n users, and exactly nλ treatment users are removed. So the observed arm counts, and the chi-square p-value, are the same in every replication. The check either flags all 8,000 replications or none.
- **Case:** Across the 81 SRM cells, only the 9 cells with n = 100,000 and λ = 0.02 flag (rate 1.0). The other 72 have rate 0.0. The false-alarm rate is exactly 0 everywhere, so the 3,996-run target at p = 0.001 measures nothing.
- **What it should be:** If each user were assigned to an arm at random (50/50), the rates would be informative. Roughly 0.15 at n = 100,000 and λ = 0.01, 0.89 at λ = 0.02, and 0.001 under the null.
- **Scope impact:** This breaks the Scope’s “every check has a measured detection and false-alarm rate” (Scope:24, 168). Peeking already meets that only by construction.

Chi-square p-value of the SRM check, the same in every replication (flags when p < 0.001):

| n per arm | λ = 0.005 | λ = 0.01 | λ = 0.02 |
| --: | --: | --: | --: |
| 1,000 | 0.911 | 0.823 | 0.653 |
| 10,000 | 0.723 | 0.478 | 0.155 |
| 100,000 | 0.263 | 0.025 | 0.000007 (flags) |

## Important

### 2. The correlated-assignment check doesn’t say whether the arm is in the ANOVA model

Where: `docs/ademp.md:177`.

- **Why it matters:** If the clusters from both arms go into one one-way ANOVA, the treatment effect itself looks like between-cluster variance.
- **Case:** n = 1,000 per arm, p₀ = 0.20, θ = δ₈₀, ρ = 0, 8,000 replications. Leaving the arm out gives a false-alarm rate of 0.027; with the arm in the model it is 0.010 (MCSE 0.0011).
- **Related gap:** The plan runs this check and the cluster-robust SE in every scenario (line 169). The clean-experiment description (lines 103–104) has no clusters, so it should say that clusters of 10 exist at ρ = 0 too.

### 3. The correlation check being validated is not the one the Scope runs on Upworthy

Where: `docs/ademp.md:177` vs Scope:38, 90.

- The plan’s check needs a cluster ID for each user. The Upworthy archive has only impressions and clicks per arm (Scope:57), so this test can’t run there.
- Whatever “over-dispersion test” Step 2 uses on Upworthy will have no simulation evidence behind it.

### 4. Aim 4 tests methods the Scope excludes, and its coverage target is undefined

Where: `docs/ademp.md:47–49, 169–170` vs Scope:54.

- Lan–DeMets alpha spending is a correction for peeking. The Scope says “correcting for it is future work”.
- Neither alpha spending nor CR1 standard errors is a Scope deliverable, and neither exists in the code.
- The plan doesn’t say which interval’s coverage is measured after stopping early: a repeated confidence interval, or the naive Wald interval at the stopping look. That choice decides whether coverage can be “restored” at all.

### 5. The library’s default z-test is not the analysis the plan evaluates, and its p-value and interval can disagree

Where: `proportions.py:18, 59–63, 73`; `docs/ademp.md:31, 168`.

- **Default vs plan:** Aim 1 checks “the library’s standard analysis”, but the default is pooled and the plan pre-registers unpooled.
- **Nothing simulates the plan’s test:** both of Day 10’s simulation tests call the default (`test_simulate.py:217, 254`).
- **The A/A test can’t tell the variants apart:** at n = 1,000 and p = 0.10, the pooled and unpooled tests are both near 5%. It also passes when the p-value is one-sided (planted bug 5, `norm.sf(z)`); other tests catch that one.
- **Disagreement, default call:** 40/1000 vs 59/1000 gives p = 0.0502 (not significant), but the interval is \[0.00001, 0.03799\], which excludes 0.
- **Disagreement, other direction:** 126/3000 vs 20/300 gives p = 0.0476 (significant), but the interval is \[−0.00446, 0.05379\], which includes 0. A user will see these contradictions.

### 6. The combined block is underspecified

Where: `docs/ademp.md:136, 281–286`.

- When users are lost in a clustered design, the plan doesn’t say which clusters lose them. That changes cluster sizes, the ANOVA and the CR1 standard error.
- With K = 5 looks, it doesn’t say whether the loss applies at every look or only at the end.
- Each choice changes the results. Deciding it after the simulation code exists needs a dated amendment.

### 7. The null-calibration criterion fails by chance across cells

Where: `docs/ademp.md:31–35` vs Scope:25, 167.

- The plan says only “close to” nominal. The Scope says “within 2 MCSE”, which a correct test misses 4.6% of the time per cell.
- If the test were exactly correct in all 9 clean null cells, at least one would still fall outside with probability 0.34. Over 27 cells it is 0.72.
- The pass rule needs to account for the number of cells before results exist.

### 8. Most of the Scope’s methods have no pre-registered plan

Where: Scope:42, 71–72, 83, 92, 173 vs `docs/ademp.md:51–55`.

- The plan’s out-of-scope list names only multiple testing and the duplicate and missing events checks.
- Not covered and not deferred: relative lift, Welch, bootstrap, CUPED, regression adjustment and the 1 − ρ² check. Also the heavy-tailed revenue, repeated-session, novelty and segment scenarios.
- The plan calibrates effects to power, while the Scope says effect sizes come from the Upworthy empirical-Bayes step.
- The acceptance item “for each method, where it holds up and where it fails” can’t be met from this plan.

### 9. `welch_ttest` silently returns NaN on NaN or infinite input, and its validation is untested

Where: `means.py:12–18`.

- **Case:** `welch_ttest([1.0, 2.0, nan], [1.0, 2.0, 3.0])` returns NaN for the statistic, p-value and interval, with no error. `bootstrap_diff_means` raises `ValueError` on the same input (`bootstrap.py:37–41`).
- **Untested checks:** deleting the alpha check (planted bug 3) or the 1-D check (planted bug 4) still passes all 228 tests. Coverage misses `means.py` lines 15, 68 and 87.

## Minor

### 10. The effect table doesn’t match the stated quantiles

Where: `docs/ademp.md:81` vs line 90.

The table was computed with exact normal quantiles. With the stated 1.960 and 0.842, the n = 1,000, p₀ = 0.20, δ₈₀ cell comes out 0.05232, not 0.05231. The code’s own fifth-decimal check (line 98) would fail if it follows the prose.

### 11. Empty early looks will look like errors

Where: `docs/ademp.md:302–305`; `proportions.py:65–67`.

At n = 1,000, p₀ = 0.01 and K = 20, the first look has 50 users per arm. Both arms have zero conversions 36.6% of the time, which gives a NaN p-value. The plan should say that a NaN at an interim look means “continue”, rather than counting it as a failed replication.

### 12. Scenario numbering and seeds are ambiguous

Where: `docs/ademp.md:143–145, 295–299`.

- Scenarios are numbered 1–243, but the child streams are indexed 0–242.
- “n, p₀, θ, then the failure factor” doesn’t say which factor varies fastest.
- `SeedSequence.spawn` is stateful: a second call gives children starting at index 243. “Rerun alone” holds only if every run spawns from a fresh `SeedSequence(20261215)`.

### 13. The z-test’s tail accuracy is untested

Where: `tests/test_two_proportion_ztest.py:58, 66`.

Replacing `norm.sf` with `1 - norm.cdf` (planted bug 1) passes all 228 tests. Every p-value assertion uses an absolute tolerance of 1e-10, the trap the devlog itself noted on Day 6.

### 14. The fixed-seed power test sits near its band edge

Where: `tests/test_simulate.py:224–258`; `simulate.py:56–59`.

Drawing treatment before control, which is a harmless change, moves seed 42 from 0.799 to 0.7904, outside \[0.792, 0.808\], so the test fails (planted bug 2). Any change to the random stream, such as a NumPy upgrade, has a real chance of tripping it. It is the only thing pinning the “control drawn first” contract.

### 15. Day 7’s coverage figures and one of its assertions

Where: `tests/test_uplift.py:64–65, 178`; `DEVLOG.md:137`.

- The assertion `k_below == 0` can never fail, because the Katz bound is built from `exp()`.
- `_coverage` skips replications with a NaN interval, so the devlog’s 0.923 and 0.970 are coverage given the interval exists.
- Enumerated exactly: 0.9222 and 0.9693 that way, or 0.9161 and 0.9629 if a NaN counts as a miss (P(x₀ = 0) = 0.0067). The plan’s rule is to count NaN replications, not drop them.

### 16. Unpooled degenerate case

Where: `proportions.py:65–67`.

With `pooled=False`, 0/50 vs 50/50 returns a NaN p-value and the interval \[1.0, 1.0\]. The pooled test gives a finite p-value. The docstring only mentions the both-arms-at-0% case.

### 17. `ComparisonResult` is missing information

Where: `results.py:7–21`.

- It stores no alpha and no standard error, and doesn’t record whether the test was pooled or unpooled.
- `ComparisonResult(method="t", df=None)` is accepted, because `method` isn’t checked at runtime.
- The plan stores each replication’s standard error (`docs/ademp.md:302`). Recovering it from the interval gives the unpooled SE even when the statistic used the pooled one.

### 18. Packaging and docs

- `statsmodels` is a runtime dependency (`pyproject.toml:14`), but only the tests import it.
- There is no `readme =` key in `pyproject.toml`, which explains the 348-byte METADATA.
- CI has no coverage gate (`ci.yml:37`). Coverage was 99%, but the Scope’s 90% target isn’t enforced.
- `README.md:9` still says only the z-test is implemented.
- The devlog leftover “`welch_ttest` input validation” (`DEVLOG.md:267`) is half done: the alpha and size checks exist, the NaN check doesn’t.

## Notes

- **Pre-registration:** the F-test false-alarm rates (finding 2) and the SRM rates (finding 1) are performance numbers for cells in the plan. Under the plan’s own amendment rule, any amendment made after this audit should record that they were seen.
- **Day 6 open question:** Student’s t in the 900/100, sd 10/30 A/A case rejects 35.9% of the time (200,000 replications, MCSE 0.001).
