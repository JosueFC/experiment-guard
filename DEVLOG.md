# Devlog

## 2026-12-14 (Week 1, day 1)

**Done**
- Created the experiment-guard repo on GitHub and initialised it locally with uv (`src/experimentguard`, `__version__ = "0.1.0"`).
- Added pyproject.toml (MIT license, Python >=3.12), a Python .gitignore that also ignores data/raw/, LICENSE and a README stub.
- Installed numpy, scipy and statsmodels, plus pytest, pytest-cov, ruff and pre-commit as dev dependencies.
- First commit and push to main.

**Learned**
- A src/ layout means tests import the installed package, not the folder next to them, so packaging mistakes show up early.
- On Windows, VS Code reads PATH only at startup, so a freshly installed tool needs a full restart.
- A failed `cd` does not stop the following PowerShell lines, which created a stray repo in the parent folder. I removed it.

**Next**
- Add ruff and pre-commit configuration and a GitHub Actions workflow, so CI is green before any real code.

## 2026-12-14 (Week 1, day 2)

**Done**
- Configured ruff (lint and format) and pytest in pyproject.toml.
- Added pre-commit hooks: whitespace, end-of-file, YAML/TOML checks, large files, merge markers and ruff.
- Wrote the first test, a smoke test for `__version__`, and watched it fail before it passed.
- Proved the hooks block a badly formatted file from being committed.
- Opened and merged my first pull request (PR #1) from `chore/day02-tooling`.

**Learned**
- Pytest only collects `test_*.py` files inside the configured `tests/` folder. A test in the wrong folder gives `collected 0 items`, not an error.
- If a pre-commit hook modifies a file, the commit is aborted. Re-stage and commit again. Run `git add` and `git commit` as one pair at a time.
- PR #1 was merged with a regular merge commit instead of a squash. I changed the repository settings so only squash merging is allowed.
- `PRE_COMMIT_HOME` points at filepulse's cache folder. Harmless for now, to revisit.

**Next**
- Add a GitHub Actions workflow that runs ruff and pytest on every push and pull request.
- Then the first real function, test first: the Monte Carlo standard error helper.

## 2026-12-14 (Week 1, day 3)

**Done**
- Added a GitHub Actions workflow running ruff and pytest on Python 3.12 and 3.13, with uv caching.
- Added CHANGELOG.md in Keep a Changelog format, with an Unreleased section.
- Protected `main` with a ruleset: pull request required, both CI checks required, no bypass.
- Proved a direct push to `main` is rejected.

**Learned**
- GitHub only lists a workflow, and its badge, once the file is on the default branch.
- Required checks can only be picked after the workflow has run once.
- `git reset` without `--hard` undoes a commit but keeps working-tree edits.

**Next**
- The first real function, test first: the Monte Carlo standard error helper.

## 2026-12-15 (Week 1, day 5)

**Done**
- Designed the public API of the first statistical test, `two_proportion_ztest`: keyword-only counts for control and treatment, returning a frozen `TwoProportionZTestResult` with the difference (p1 - p0), z, two-sided p-value and confidence interval.
- Chose the pooled standard error by default for z and p, matching statsmodels' `proportions_ztest`, with `pooled=False` for the unpooled Wald test that docs/ademp.md pre-registers. The confidence interval is always unpooled.
- Wrote the tests first and watched them fail with an ImportError: 4 reference cases against statsmodels to within 1e-10, 4 hand-calculated cases with the arithmetic in comments, and clear `ValueError`s for invalid input.
- Implemented the function and merged it in PR #6, with both CI checks green.

**Learned**
- The pooled SE assumes p1 = p0, so it fits the test of H0 but not a confidence interval around a non-zero difference.
- `bool` is a subclass of `int` in Python, so integer checks must reject `True` and `False` explicitly.
- `norm.sf(z)` is more accurate than `1 - norm.cdf(z)` far in the tail, where the subtraction rounds to 0.
- pytest collects any imported function whose name starts with `test_`, such as statsmodels' `test_proportions_2indep`, so import the module instead.

**Next**
- Remember `pooled=False` when the simulation code runs the naive analysis.

## Week 1 summary

Set up the repo with a src/ layout, ruff, pytest, pre-commit and CI on Python 3.12 and 3.13, with `main` protected behind pull requests and green checks. Pre-registered the simulation study plan (docs/ademp.md) before any simulation code existed. Shipped the first statistical function, the two-proportion z-test, test first.

## 2026-12-16: Week 2, Day 1 (Day 6): Welch's t-test, part 1

**Did**
- Added `ComparisonResult`, a frozen, slotted result type to be shared by the z-test and Welch's t-test.
- Enforced the invariant "df is None iff method is z" in `__post_init__`, with tests for all four method/df combinations.
- Full suite: 85 passing (81 existing + 4 new). Commit `1a2c5f6`.

**Learned**
- Pooling variances makes Student's t anti-conservative when the smaller arm is noisier, and conservative when the larger arm is.
- One dataclass with optional `df` is simple but permits invalid states, so the invariant needs runtime validation. Move to subclasses if test-specific fields multiply.
- `pre-commit run --all-files` only checks files git tracks, so new files need staging first.

**Next**
1. Move `two_proportion_ztest` onto `ComparisonResult` without changing any expected values.
2. Write `tests/test_welch.py` against `scipy.stats.ttest_ind(equal_var=False)`.
3. Implement `welch_ttest`, including Welch-Satterthwaite df and the CI.

**Open questions**
- What is Student's actual Type I error in the 900/100, sd 10/30 A/A case?
- Why not give the z-test `df=math.inf` instead of `None`?
- Has `docs/week1-devlog` been merged into main?

## 2026-12-17: Week 2, Day 1 (Day 6): Welch's t-test, part 2

**Did**
- Moved `two_proportion_ztest` onto `ComparisonResult` (`z` renamed to `statistic`, `method="z"`, `df=None`). Existing z-test tests changed only in how they read the field, with no expected value edited.
- Implemented `welch_ttest` in `means.py` and exported it from the package: Welch-Satterthwaite df, t-based p-value and CI, treatment minus control.
- Reference tests against `scipy.stats.ttest_ind(equal_var=False)` to 1e-10 on statistic, df, p-value and both CI bounds, in three cases: very unequal variances and sizes (900/100, sd 10/30), one constant arm, and tiny samples (n=5 and n=8) at alpha 0.05 and 0.01. The tiny-sample test also checks directly that the interval is wider than a normal-quantile one.
- Added a symmetry test: swapping the arms negates the difference and statistic, leaves df and p unchanged, and swaps and negates the CI bounds.
- Bug raised in review, then fixed by me with a failing test first: constant samples have a rounding-noise variance of about 1e-29, so the function returned t = 1.98e16, p = 0 and a confident CI. It now detects constant arms exactly with `np.ptp == 0` and returns NaN when both are constant. I decided that a single constant arm is still well-defined, because the other arm supplies the variance.
- Full suite: 91 passing. Day 6 "Done when" met: three SciPy cases and one shared result type.

**Learned**
- A rename grep can't see field names stored as strings (`getattr(result, "z")`). The tests found it.
- `slots=True` plus `frozen=True` turns an assignment to a non-existent field into a confusing `TypeError`, not a `FrozenInstanceError`.
- `se == 0` is the wrong test for "no variance" in floating point.
- Two implementations agreeing on the normal case doesn't cover the degenerate one, and a large-n test barely notices a normal quantile used in place of a t quantile. The n=5 and n=8 case catches it.
- With an absolute tolerance, a test on a very small p-value can't fail. Use a relative tolerance there.
- SciPy itself warns about catastrophic cancellation on nearly constant data, which confirms the bug class.

**Open questions**
- Student's actual Type I error in the 900/100, sd 10/30 A/A case (still to calculate).
- `df=math.inf` for the z-test instead of `None`: argue for or against.
- Should nearly constant (not exactly constant) samples be flagged?
- Check whether pre-commit's cache is shared with filepulse (`echo $env:PRE_COMMIT_HOME`).

**Next**
1. A docstring for `ComparisonResult`, including that `difference` is treatment minus control.
2. Input validation for `welch_ttest` (NaNs, `alpha`, empty input), with tests first.
3. Day 7: absolute and relative uplift with delta-method intervals.

## Day 7 – Absolute and relative uplift

**Done**
- Added `proportion_lift` and `LiftResult` in `uplift.py`, exported from the package.
- Absolute lift (p1 − p0) with an unpooled Wald interval, written independently of `two_proportion_ztest` so the agreement test is not circular.
- Relative lift (R − 1) with two intervals: linear delta method (`R ± z·R·SE_log`) and Katz log interval (`exp(ln R ± z·SE_log) − 1`, default).
- Extracted `_validation.py` (shared count/alpha checks); proved the refactor with a mutation check (4 failures when the message was changed, 91 tests green before and after).
- 36 tests in `test_uplift.py`; full suite 127 passed.

**What I learned**
- The delta method for a ratio fails when the control count is small: the SE of R grows like 1/√x0, the ratio is skewed, and a symmetric interval can fall below −100%.
- In my simulation (n=1000/arm, p0=0.005 → p1=0.015, 200,000 reps), delta coverage was 0.923 and Katz 0.970; the delta lower bound was below −1 in 57.6% of reps. At p0=0.4 both were ~0.950.
- Correction (2026-12-22, finding 15): those rates skipped replications with no interval (about 0.7% at p0=0.005). Counting them as misses, delta coverage is 0.916 and Katz 0.963 (200,000 reps, seed 3). The below −1 share (57.6%) is among defined intervals.
- The bootstrap disagrees with both intervals at 5/1000 vs 15/1000, so a larger sample size is the real fix, not a better formula.
- Mutation check on the Katz lower bound (dropping `- 1`): exactly the 2 tests that pin its value failed.

**Decisions**
- `relative_se` is the delta-method SE (`R·SE_log`) for both methods; the Katz interval is built from `SE_log`, so it cannot be rebuilt as `lift ± z·relative_se`.
- `x0 == 0`: relative fields are NaN (0 denominator). `x1 == 0`: relative lift −1.0 with NaN SE/interval.
- Absolute interval with both arms at 0 successes is degenerate [0, 0] (known Wald weakness; not fixing today).

**Leftovers**
- Docstring for `proportion_lift` / `ComparisonResult`; fix "Tests for…" module docstrings in `proportions.py` and `means.py`.
- `welch_ttest` input validation (NaN, alpha, empty) with tests first.

**Next**
- Day 8 - Bootstrap intervals

## Day 8 – Bootstrap intervals

**Done**
- Added `bootstrap_diff_means` in `bootstrap.py` with a frozen `BootstrapResult`: a percentile bootstrap interval for the difference in means, driven by a seeded `np.random.Generator`. Exported from the package.
- Resampling is done in chunks (`_CHUNK_ELEMENTS`) so memory stays bounded for large samples.
- Full suite 163 passed.

**Results against "Done when"**
- Same seed gives the same interval.
- 10,000 resamples on 10,000 rows: 2.46 s on the first run, then 1.29 to 1.57 s.

**What I learned**
- Prefer BCa over the percentile interval when the sampling distribution is skewed or biased—small samples, heavy-tailed metrics, or ratios with a noisy denominator like Day 7's `5/1000` vs. `15/1000` lift—or when the standard error shifts with the parameter; for large-sample differences of means the two usually nearly coincide, so the extra jackknife pass rarely pays off.
- `np.random.default_rng` builds a fresh Generator from an int and passes an existing Generator through unchanged, so a seed passed inside a loop repeats the same draw. This is the trap I reused on Day 10.
- Mutation check: 2 failed, 34 passed.
- Index arrays of dtype `int32` were about 10% faster than `int64`, but they tie fixed-seed results to the dtype, so I dropped the change.

**Leftovers**
- BCa interval and a bootstrap coverage simulation.

**Next**
- Day 9 - Power and sample size

## Day 9 – Power and sample size

**Done**
- Added `sample_size_two_proportions(*, baseline_rate, relative_mde, alpha, power) -> int` in `power.py`, exported from the package, with a private `_sample_size_exact` helper.
- Closed form for equal groups, two-sided: `n = [z_{1-α/2}·√(2p̄(1−p̄)) + z_power·√(p1q1 + p2q2)]² / (p2 − p1)²`, rounded up with `math.ceil`.
- 35 tests in `test_power.py`; full suite 198 passed.

**Results against "Done when"**
- Reference case (10% baseline, 20% relative MDE, α = 0.05, power = 0.80): exact 3,840.85 → **3,841** per group.
- Difference from statsmodels is explained in the docstring and pinned by two tests.

**What I learned**
- The critical-value term sets the rejection cutoff under the null hypothesis, where both arms are assumed to share one rate, so it uses the pooled variance. The power term measures how often the observed difference clears that cutoff under the alternative hypothesis, where the arms actually have different rates, so it uses the unpooled variance. Each term simply matches the variance of the hypothesis it describes.
- Which variant gives 3,841: pooled H0 + unpooled H1 (3,840.85). All-unpooled gives 3,838.10 (3,839); all-pooled 3,842.03 (3,843); Cohen's h formula 3,834.61.
- The pooled H0 variance exceeds the unpooled one by exactly (p2 − p1)²/2, which accounts for about 2.75 of the 6.25 gap to statsmodels at the reference case; the rest is the arcsine approximation.
- statsmodels `NormalIndPower` (Cohen's h) is 0.04–0.20% below this formula at 20% relative MDE for baselines of 1–50%, and diverges for large jumps (0.01 → 0.05: +13.8%; 0.80 → 0.96: +11.4%). The 0.5% tolerance only describes the regime I measured; a separate test records the divergence.
- `0.10 * (1 + 1e-20)` equals `0.10` in floating point, so δ = 0 and the function would raise `ZeroDivisionError`; it now raises a `ValueError` ("relative_mde is too small").
- Mutation check (dropping the factor 2 in `2·p̄(1−p̄)`): 9 failed, 26 passed. Reference, rounding, statsmodels and large-jump tests failed; symmetry, monotonicity and validation tests still passed, so they cannot catch a wrong coefficient. The independent anchors (3,841 and statsmodels) are what do.
- The export commit said "nothing to commit" because I had not edited `__init__.py`. The suite imports from `experimentguard.power`, so it passed without the export.

**Decisions**
- Relative MDE only, positive only (no decreases), equal group sizes, two-sided. Raises `ValueError` if `baseline_rate * (1 + relative_mde) >= 1`.
- Keyword-only arguments, consistent with the rest of the project.

**Leftovers**
- A public-API test (every name in `__all__` importable from the package).
- Record the statsmodels version used for the comparison.
- Optional: `power_two_proportions(n, ...)` for a round-trip test; unequal allocation; one-sided tests.
- Earlier list: docstrings for `ComparisonResult` and `proportion_lift`, module docstrings in `proportions.py` and `means.py`, `welch_ttest` input validation, `PRE_COMMIT_HOME`, BCa and a bootstrap coverage simulation.

**Next**
- Day 10.

## Day 10 – Simulator core and release v0.1.0

**Done**
- Added `simulate_binary_experiment(*, baseline_rate, relative_lift, n_control, n_treatment, seed)` in `simulate.py`, returning a frozen `SimulatedExperiment` (aggregate counts from `rng.binomial`, plain `int` fields that feed `two_proportion_ztest` directly). Exported from the package.
- 27 tests in `test_simulate.py`; full suite 225 passed.
- `CHANGELOG.md` now has a `[0.1.0]` section covering Days 1 to 10; `pyproject.toml`, `__version__` and `test_version.py` all say 0.1.0; `uv build` produces the sdist and wheel, and the wheel lists all modules including `simulate.py`.
- Repaired `DEVLOG.md`: removed a pasted terminal session and restored the missing Day 8 entry.

**Results against "Done when"**
- A/A rejection rate over 10,000 runs (seed 42, n = 1,000 per arm, p = 0.10): **0.0521**, inside 5% +/- 2 MCSE = [0.0456, 0.0544]. The test is in the suite.
- Stretch: power at n = 3,841 per arm (the Day 9 reference case): **0.799**, inside 0.80 +/- 2 MCSE = [0.792, 0.808].
- `v0.1.0` tag and GitHub Release: created from `main` after this PR was merged.

**What I learned**
- A "within 2 MCSE" band (MCSE = √(0.05·0.95/10,000) ≈ 0.00218) is roughly a 95% check, so a valid z-test still fails it about 4.6% of the time on a fresh random seed; fixing the seed turns it into a deterministic regression guard rather than proof.
- The seed contract matters more than the simulator. `default_rng(42)` inside a loop repeats the same draw, so the A/A rate came out exactly 0.0 and the power rate exactly 1.0 under that mutation. One Generator is built before the loop and passed as `seed=rng`.
- Mutation check 1 (hard-coded `default_rng(42)`): 3 failed, 23 passed. The same-int-seed test stayed green, which exposed a gap: nothing checked that different int seeds differ. I added that test; mutation check 2 gave 4 failed, 23 passed.
- `inf > -1` is true, so `relative_lift` needs its own finiteness check.
- Seeds were fixed once before running, with a written rule: if a fixed-seed test ever fails, do not re-seed; run about 20 other seeds to tell an unlucky seed from a bug.
- A scratch file left in `src/experimentguard/` would have shipped in the wheel. Scratch files live outside the package, and scripts run with `uv run python`.

**Decisions**
- The simulator returns aggregate counts, not rows. That is enough for the z-test but not for CUPED, sequential tests or bootstrap on arrays, which will need a row-level simulator.
- `relative_lift` parameterisation, consistent with Day 9's `relative_mde`. A target rate of exactly 1 is valid.

**Leftovers**
- A public-API test (every name in `__all__` importable from the package).
- Record the statsmodels version used for the comparison.
- Move the shared positive-integer check into `_validation.py` (bootstrap `n_resamples` and simulate `n_*`).
- Check why the wheel `METADATA` is only 348 bytes (README may not be set as the package description).
- Earlier list: docstrings for `ComparisonResult` and `proportion_lift`, module docstrings in `proportions.py` and `means.py`, `welch_ttest` input validation, `PRE_COMMIT_HOME`, BCa and a bootstrap coverage simulation.

**Next**
- Day 11.


## 2026-12-21 – Public API test and release cleanup

**Done**
- Added `tests/test_public_api.py` (3 tests) pinning what `experimentguard` exports: a hand-written list of the 11 expected names, a check that each resolves with `getattr`, a check that `__all__` equals that list as a set, and a check that `__all__` is sorted with no duplicates (and no duplicates in the expected list).
- Full suite 228 passed.
- Release chores after v0.1.0: CHANGELOG date corrected to 2026-12-20, `**Next**` added to the Day 8 entry, `uv` back on the PATH after restarting VS Code, PR #14 box ticked and its branch deleted, stale `result.py` tab closed.

**Results**
- Mutation checks, one at a time and reverted between runs: (a) import line commented out, 1 failed, 2 passed (the resolve test, naming both missing names); (b) `"SimulatedExperiment"` removed from `__all__`, 1 failed, 2 passed (the set comparison); (c) a made-up name appended to `__all__`, 2 failed, 1 passed (the set comparison and the sort check). Each test failed for its own mutation and not for the others.

**What I learned**
- Because the existing suite only imports from submodules, the package root was never exercised; running mutations matters especially when a new test passes on the first try, since a green run alone does not prove it catches the bug.
- A test that loops over `__all__` cannot catch a name that was never added, which is exactly what happened on Day 10. The expected list is a second, independent source of truth, so an API change becomes a deliberate edit.
- Importing a package does not check `__all__`; only `from package import *` does. A name can be listed but not imported, or imported but not listed, and each needs its own check.
- A sort check must use plain `sorted()`, because the existing order (capitals, then `_`, then lowercase) is character order, not case-insensitive order.
- I committed on `main` by mistake because I skipped `git switch -c`. The push failed, nothing reached GitHub, and I recovered with `git switch -c` then `git branch -f main origin/main`. Before committing, `git branch --show-current` should not print `main`.

**Leftovers**
- Record the statsmodels version used in the Day 9 comparison.
- Move the shared positive-integer check into `_validation.py` (bootstrap `n_resamples` and simulate `n_*`).
- Check why the wheel `METADATA` is only 348 bytes (README may not be set as the package description).
- `PRE_COMMIT_HOME` still points at `filepulse\.pre-commit-cache`.
- Earlier list: docstrings for `ComparisonResult` and `proportion_lift`, module docstrings in `proportions.py` and `means.py`, `welch_ttest` input validation, BCa and a bootstrap coverage simulation.

**Next**
- Day 11.


## 2026-12-21: Fix 1 (Audit 1 plan amendment)

**Done**
- Wrote Amendment 1 in docs/ademp.md (findings 1-8, 10-12): random
  assignment, clumping separated from outcome correlation, count-dispersion
  test, exact null pass rule, Aim 4 removed. 270 scenarios.

**Learned**
- A data-generating shortcut can invalidate the check it is meant to evaluate: fixed arm sizes collapsed the SRM rate to 0 or 1, and a cluster-ID ANOVA could not run on aggregate counts, so the DGP and diagnostics have to match both sampling randomness and the target schema before code is written.

**Next**
- Fix 2: code fixes on fix/audit-1, tests first.
- Second ADEMP plan (Welch, bootstrap, CUPED, misspecification): by Day 20.

## 2026-12-21: Fix 2, part 1 (Audit 1 code fixes)

**Done**
- Made the two-proportion z-test unpooled by default (finding 5). Added four
  tests that the default p-value and interval agree; all failed before the
  change.
- Updated 7 tests that relied on the pooled default. Suite: 232 passed.
- ComparisonResult now records alpha, se and pooled, and rejects an unknown
  method or a pooled Welch result (finding 17). Suite: 237 passed.
- welch_ttest rejects NaN and infinite input, and its input checks now have
  tests (finding 9). Suite: 250 passed.
- simulate_binary_experiment assigns users at random and accepts cluster_size
  (finding 1, part of findings 2 and 3). Outcome correlation not yet simulated.
  Suite: 254 passed.

**Learned**
- Pairing a pooled p-value with an unpooled Wald interval mixes two variance
  assumptions, so significance and whether the interval excludes 0 can
  disagree near `alpha` (especially with unequal arm sizes); making
  `pooled=False` the default aligns both on the same standard error whenever
  it is positive, leaving only zero-SE cases like 0% vs. 100%.

**Next**
- Then finding 9 (welch_ttest NaN/inf) and random assignment in simulate.py.
- Finding 16: test the 0% vs 100% unpooled case (Fix 3).


## 2026-12-22: Fix 2, part 2 (count-dispersion check)

**Done**
- Added count_dispersion_test, the batch check for clumped assignment from
  Amendment 1, and exported it from the package root.
- Tested it on two hand-worked cases, against the simulator (a clustered set is
  flagged; the false alarm rate under random assignment is within 1% +/- 2
  MCSE) and on invalid input. Suite: 265 passed.

**Learned**
- Centring the z-scores separates the two failures: a shift shared by every
  experiment is left to the SRM check, and only excess spread counts as
  clumping. This cancellation is exact only for equal-sized experiments.
- Bad input can look like a clean result: a NaN p-value is never below alpha,
  so the check has to raise instead.

**Next**
- Fix 3: the minor audit findings, then tag audit-1-fixed and release v0.1.1.
- Simulate outcome correlation before Day 21.
- Second ADEMP plan (Welch, bootstrap, CUPED, misspecification): by Day 20.

## 2026-12-22: Fix 3, part 1 (minor audit findings)

**Done**
- p-value tests now use a relative tolerance, plus a far-tail z-test case
  (finding 13). Verified it fails if norm.sf is replaced by 1 - norm.cdf.
- Added a test that pins the simulator's draw order (finding 14). Verified it
  fails when the two conversion draws are swapped. Suite: 268 passed.

**Learned**
- Absolute tolerances break down on tiny p-values, allowing 0.0 to pass when compared with 1e-36.

**Next**
- Finding 15 (Day 7 coverage helper), 16 (0% vs 100% case) and 18 (packaging,
  coverage gate, README).
- Then tag audit-1-fixed and release v0.1.1.

## 2026-12-22: Fix 3, part 2 (minor audit findings)

**Done**
- Coverage helper counts missing intervals as misses; Day 7 figures corrected
  (finding 15). Added the 0% vs 100% unpooled test (finding 16).
- statsmodels is dev-only, the README is in the package metadata and rewritten
  to match what exists, and CI enforces 90% coverage (finding 18). Suite: 270
  passed.
- Recorded from Audit 1 (Day 6 open question): with 900 vs 100 users and SDs of
  10 vs 30, Student's t rejects 35.9% of A/A tests (200,000 replications,
  MCSE 0.001). This supports Welch as the default.

**Next**
- Merge, tag audit-1-fixed and release v0.1.1, then Day 11.

## 2026-12-22: Day 11 started (Upworthy data), blocked

**Done**
- Created feat/upworthy-download. No data downloaded yet.
- OSF (osf.io/jd64p) was unavailable during COS system maintenance (posted
  2026-12-22 21:27 EST): the API returned 500 and the project pages showed
  "Page Not Found".
**Next**
- Retry OSF; download the exploratory file only and record its SHA-256.
- Write the download tests and script against local files.

## 2026-12-23: Day 11 (Upworthy exploratory data)

**Done**
- scripts/download_upworthy.py downloads the exploratory file from OSF
  (osf.io/jd64p) and checks it against OSF's published SHA-256. 4 tests.
- 22,666 rows (one per package), 4,873 tests, 2013-01-26 to 2015-04-29. No nulls
  in test id, created_at, impressions or clicks; no row has clicks > impressions.
- The file has no problem column. Derived it from created_at (2013-06-25 to
  2014-01-10 inclusive): 4,278 rows and 1,050 tests (21.5%; the site reports 22%
  for the archive). No test is mixed. 3,823 tests remain unflagged.
- Median impressions per arm: 3,118 unflagged, 3,197 flagged.

**Columns**
- column00: unnamed, probably an exported row number. created_at, updated_at:
  timestamps. clickability_test_id: test key. impressions, clicks: counts per
  package. test_week: integer. winner, first_place: booleans.

**Learned**
- Two-arm tests are rare. Only 127 of 4,873 tests have two arms, so the two-arm count-dispersion check cannot be applied to most of the archive.

**Next**
- Day 12: dbt staging models.
- Before Day 15: amend the plan with a multi-arm definition of the check.

## 2026-12-23: Day 12 (dbt project and staging)

**Done**
- dbt project in transform/ (dbt-duckdb), with the exploratory CSV declared as
  a source. Run dbt from transform/, since the CSV path is relative to it.
- stg_upworthy__packages: one row per package, renamed and typed, with the
  derived problem flag. 7 data tests; dbt build PASS=8.
- package_id (column00) is unique. Row and test counts match Day 11: 22,666
  rows, 4,873 tests, 1,050 flagged.

**Learned**
- source() points at data dbt reads but does not build; ref() points at what dbt
  builds. Both record dependencies, which set the build order.

**Next**
- Day 13: the rest of the dbt work.
- Before Day 15: amend the plan with a multi-arm definition of the dispersion
  check.

## Day 13: dbt marts (2026-12-23)

**Done**
- Added `fct_arms` (one row per arm: impressions, clicks, click rate).
- Added `fct_tests` (one row per test: number of arms, total impressions,
  flagged-window indicator, arm design).
- Added `unique`, `not_null`, `relationships` and `accepted_values` tests.
- `dbt build`: PASS=23 (3 models, 20 tests).
- Generated dbt docs; lineage runs from the source through staging to both marts.

**Decisions**
- Staging stays a view; marts are tables, since later analysis reads them repeatedly.

**Checks**
- 4,873 tests, 22,666 arms, 1,050 tests in the flagged window, 127 two-arm tests.

**Notes**
- dbt must be run from `transform/`.

**Next**
- Day 14: sample ratio mismatch (SRM) check.
- Before Day 15: amend the analysis plan with a multi-arm count-dispersion definition.

## Day 14: sample ratio mismatch check (2026-12-23)

**Done**
- Added `srm_check` (chi-square goodness of fit, 2 or more arms, equal shares
  by default, alpha = 0.001). 324 tests pass.
- Added `scripts/run_srm.py` and ran it on every exploratory test.

**Results (exploratory split)**

| Group | Tests | Flagged | Rate | Predicted before running |
|---|---|---|---|---|
| Flagged window | 1,050 | 735 | 70.0% | 20-60% |
| Outside window | 3,823 | 18 | 0.5% | 1-10% |

**Notes**
- Assumes equal intended allocation; the archive documents no fixed scheme.
- Outside the window, 18 flags exceeds the about 4 expected by chance. Cause unknown.
- The window is a date-based label, not a per-test diagnosis.

**Next**
- Before Day 15: amend the analysis plan with a multi-arm count-dispersion
  definition.

## Day 15: set-level checks (2026-12-24)

**Done**
- Added and merged Amendment 2 to the analysis plan before writing any code (#25).
- Added `setlevel.py`: pooled dispersion (primary), imbalance count
  (secondary) and the expected-count-below-5 exclusion. 336 tests pass.

**Decisions**
- Flagged results report only Amendment 2's claim; counts alone cannot say
  why they vary.
- Equal intended shares only, for now.
- Kept the two-arm `count_dispersion_test`, although the plan no longer uses it.

**Checks**
- On synthetic data, null and clumps-of-10 firing rates fall within the test
  bounds.
- No set-level statistic has been computed on Upworthy.

**Next**
- Day 15b: count-only block (scenarios 271-286), pass rule on the null cells,
  then tag `setlevel-frozen`.

## Day 15b, part 1: count-only simulation code (2026-12-24)

**Done**
- Exported arms and total impressions per test to
  `data/derived/upworthy_test_sizes.csv`.
- Added `countblock.py`: vectorised SRM, set-level decisions, clump groups, arm
  assignment and the 8 mechanisms. 400 tests pass.

**Decisions (made before any scenario was run)**
- Draw arms and totals as a pair from the same real test.
- Mechanism 6 always takes the loss from the last arm.
- The pass rule uses the MCSE at the nominal rate: 76-124 flags for pooled,
  40-78 for the count check.

**Checks**
- 4,873 tests, 127 with two arms, none with one. Arms add up to 22,666.
- Smallest average is 21.5 impressions per arm, so the below-5 rule excludes
  no test.
- Vectorised decisions match the scalar checks that will run on Upworthy.
- Average dispersion matches theory for all 8 mechanisms (two arms, made-up
  sizes).
- No set-level statistic has been computed on Upworthy, and no scenario has
  been run.

**Learned**
- Clumps of m multiply the expected SRM statistic by m.
- A test can agree with wrong code: I had clumps of 10 instead of 2 for partial
  clumping, in both places. Settings must be checked against the plan.

**Prediction (from chi-square theory, before the run)**
- Mechanisms 4 and 8 have similar dispersion (1.5 and 1.45). The imbalance
  count should separate them, because it counts how many tests have p < 0.5 and
  ignores how large any one statistic is.
- Mechanism 8 breaks one test, so its count rate stays below 1%. Mechanism 4
  raises ten tests' chance of p < 0.5: about 3% of sets flagged with two arms
  and 8-10% with drawn arms.
- The pooled check should barely separate them with two arms, and by roughly
  10-15 points with drawn arms.

**Next**
- Run once from clean main, then tag if it passes

## Day 15b, part 2: frozen count-only run (2026-12-24)

**Done**
- Ran scenarios 271-286 once from clean `main` at `1541061`. Rates with MCSE are
  in `docs/count_block.md`; every set's decisions are saved.

**Results**
- Both checks pass both null cells: pooled 85 and 104 flags (76-124 allowed),
  count 69 and 56 (40-78 allowed).
- The pooled check flags at least as often as the count check in every failure
  mechanism.
- A steady 1% loss is hard to detect: pooled flags 14.1% of sets with two arms
  and 3.3% with drawn arms.
- Arm shares that differ by 10% make both checks fire in every set, so results
  on Upworthy depend on the equal-allocation assumption.

**Prediction check**
- Held. Count rate for mechanism 4: 2.6% and 9.6%; for mechanism 8: 0.93% and
  1.02%. Pooled gap: 1.0 point with two arms, 13.7 with drawn arms.

**Next**
- Write the Upworthy set-formation code, using synthetic data only, then Audit 2.
- No set-level statistic has been computed on Upworthy.

## Day 15c, part 1: set-formation rules and timestamp (2026-12-25)

**Done**
- Merged Amendment 3 (#29) before writing any set-formation code.
- Added `first_created_at` to `fct_tests`, with a `not_null` test. `dbt build`:
  PASS=24.

**Decisions**
- A test is dated by its earliest arm, and ties are broken by id as text.
- A test is inside the window if any arm is. Dates are compared as stored,
  because the archive's time zone is unknown.
- φ covers complete sets only.
- The exploratory file has no `problem` column, so dates define the window, not
  the archive's flag.

**Checks**
- No sets have been formed and no set-level statistic has been computed on
  Upworthy.

**Open**
- The `not_null` tests would stop the build on a missing timestamp, but
  Amendment 3 says to exclude and count. Settle this in
  `docs/confirmatory_plan.md`.

**Next**
- Write `tests/test_setformation.py`, then `setformation.py`, on synthetic data
  only. Then Audit 2.

## Day 15c, part 2: set-formation code (2026-12-25)

**Done**
- Added `setformation.py`: sort by time then id, split into segments, exclude,
  then cut into sets of 20. It returns the sets, the dropped tests and the
  number excluded for each segment, and one count of tests with no timestamp.
- 16 tests on synthetic records; 416 tests pass in total.

**Decisions**
- A repeated id, or a flag that contradicts the date, raises `ValueError`. Flag
  and date come from the same rows, so a contradiction means an upstream bug.

**Learned**
- My first tests passed on code that sorted by id only, because my made-up ids
  followed time order. Test data must be able to tell right code from wrong.

**Checks**
- No sets have been formed and no set-level statistic has been computed on
  Upworthy.

**Next**
- Write the rest of Amendment 2, change 6 (marts to records, flagged shares and
  φ with intervals) on synthetic data, then Audit 2.

## Day 15d: segment summary and run script (2026-12-26)

**Done**
- Merged Amendment 4 (#31) before writing the code: Clopper-Pearson for flagged
  shares, a bootstrap over sets for φ, and a second φ interval from runs of 4
  consecutive sets.
- Added `segmentsummary.py` (#32): flagged shares and φ for one segment.
- Added `scripts/run_set_level.py`: the query from the marts to records, the
  seeds, the report and a guard. 444 tests pass.

**Decisions**
- Clopper-Pearson over Wilson: near 1%, Wilson covered as little as 89%.
- The number of resamples and the run length are constants, not arguments, so
  the registered analysis can't be run with other values unnoticed.
- The run script stops before opening the database unless the code is exactly
  the `setlevel-frozen-2` commit, the tree is clean and no report exists.

**Learned**
- If faults cluster in time, a 95% interval can cover far less: about 60% in
  made-up data. Runs of 4 sets help but don't fix it.
- Tests with only two kinds of set couldn't tell a 90% interval from a 95% one.
  An independent calculation on varied sets could.

**Checks**
- All tests use synthetic data. No sets have been formed and no set-level
  statistic has been computed on Upworthy.

**Next**
- Audit 2, in a separate chat. Then fix its findings, tag `setlevel-frozen-2`
  and run once on the exploratory split.

## Audit 2 fixes, part 1: amendment and dbt test (2026-12-27)

**Done**
- Audit 2 reviewed `cdd87aa` (tag `audit-2`). It found no error in the
  statistics, 8 important findings and several minor ones. Both audit reports
  are in `docs/audits/` (#35).
- Merged Amendment 5 (#34) before any fix: one run enforced by a pushed tag, a
  verified data file, a fresh rebuild and saved per-set results.
- Finding 5: `tests/test_dbt_models.py` runs a real `dbt build` on a made-up CSV
  and checks the marts, the query and the segments. 447 tests pass.

**Learned**
- `dbt build` passed on all 13 SQL bugs planted to test this. `not_null` and
  `unique` check the shape of the data, not whether the logic is right.
- Using the latest arm instead of the earliest swaps two tied tests, which would
  change which tests share a set.

**Checks**
- No sets have been formed and no set-level statistic has been computed on
  Upworthy.

**Next**
- Fix 6, run safety (findings 1, 2 and 3), then Fix 7, the report.
- Later PR: README, changelog, Scope of Work, the "Held" wording, old test
  tolerances and multi-arm mechanism tests.

## Audit 2 fixes, part 2: run safety (2026-12-27)

**Done**
- Findings 1, 2 and 3, following Amendment 5, changes 1 and 2. The frozen run
  now works in three stages: checks that open no data; hash check, rebuild and
  set formation; then the pushed run tag and the first statistic.
- It stops if the library comes from another checkout, a report exists or was
  ever committed, there are uncommitted changes, either tag is wrong, GitHub
  can't be reached, the raw file has changed, or `dbt build` fails.
- The marts are rebuilt into a new, temporary database file, so old tables can't
  be read. 465 tests pass.

**Decisions**
- The run tag is pushed after set formation and before the first statistic. If
  the push fails, the local tag is deleted and nothing is computed.
- `git ls-remote` gives the tag object for an annotated tag, not its commit, so
  the check reads the line ending in `^{}`.
- The script is now run as a module, from the repo root:
  `uv run python -m scripts.run_set_level --frozen-run`.

**Checks**
- All tests use made-up data and a scratch git remote. No sets have been formed
  and no set-level statistic has been computed on Upworthy.

**Next**
- Fix 7, the report: findings 4, 6 and 7, and the minor ones about the report.

## Audit 2 fixes, part 3: the report (2026-12-27)

**Done**
- Findings 4, 6 and 7, following Amendment 5, changes 3 and 4. The run saves one
  row per complete set to `data/derived/upworthy_set_level_sets.csv`.
- The report now gives the nominal rates, says that the flagged-share intervals
  are too narrow if bad sets cluster in time, gives the coverage of the interval
  from runs of 4, and says that Day 14 had already found excess flags outside
  the window.
- `tests/golden/set_level_report.md` holds the whole expected report for made-up
  data. All five report breaks from the audit now fail a test. 475 tests pass.
- Tests pin the 0.01 threshold, the master seed, the expected counts and both
  tag names.

**Decisions**
- The per-set rows are saved just after the run tag and before the summaries, so
  a later crash can't lose them.
- Single-arm tests are not counted separately: they fail a dbt test, so they stop
  the run.

**Learned**
- Comparing reports can't show that a safety check was deleted, because good data
  gives the same report either way. It needs a test with bad data.

**Checks**
- All tests use made-up data. No sets have been formed and no set-level statistic
  has been computed on Upworthy.

**Next**
- Tag `audit-2-fixed` and have the auditor check `audit-2..audit-2-fixed`. Then
  tag that commit `setlevel-frozen-2` and make the run.
- Later PR: README, changelog, Scope of Work, the "Held" wording, old test
  tolerances and multi-arm mechanism tests.

## Audit 2 fixes, part 4: before the freeze (2026-12-27)

**Done**
- The auditor checked `audit-2..audit-2-fixed` (`857454c`). Findings 1 to 7 are
  fixed, and three new items had to be fixed before the freeze. The check is in
  `docs/audits/`.
- Failed push: the script now asks GitHub whether this exact tag arrived, and
  tries again if it can't be reached. Before, a lost reply could use up the only
  run with nothing computed.
- Output files: both are tested before the run tag is pushed.
- Report: it now says that sets can be flagged by chance and that longer runs of
  bad sets make the flagged-share intervals worse.
- dbt no longer receives `DBT_` variables, which could point it at another
  project. A made-up test entirely on 2013-06-24 checks the window's first day.
- 485 tests pass.

**Correction**
- Part 2 says the run stops if a report "was ever committed". The history check
  misses a report on a branch that hasn't been fetched, and one added and then
  deleted on a merged branch. The run tag covers both.

**Learned**
- A failed command doesn't prove that nothing happened: the push can arrive while
  its reply is lost. Only the tag's own object id shows that it is this run's tag.

**Checks**
- All tests use made-up data. No sets have been formed and no set-level statistic
  has been computed on Upworthy.

**Next**
- A short confirmation from the auditor, then `setlevel-frozen-2` and the run.
- Before the confirmatory run: a check for negative impressions, and the parts
  listed in Amendment 5, change 5.
- Later PR: README, changelog, Scope of Work, the "Held" wording, old test
  tolerances, multi-arm mechanism tests, and the `k_below == 0` assertion in
  `tests/test_uplift.py`, which can never fail.

## Accidental download of the confirmatory split (2026-12-27)

**What happened**
- 17:14: while I was looking for the exploratory file's hash on OSF, "Download As
  Zip" downloaded the whole archive, including the confirmatory and holdout
  splits. I unzipped it and saw file names, sizes and dates.
- I didn't open either split, and nothing else read them. `Downloads` isn't
  backed up or synced.
- 17:23: I permanently deleted the `.zip` and the folder.

**Decisions**
- Recorded as a deviation in Amendment 6. Nothing in the plan changes, because
  nothing in either split was seen.
- From now on, single files only, from their own links.

**Checks**
- The exploratory file from that download, my copy in `data/raw/` and the hash in
  `scripts/download_upworthy.py` all match. OSF publishes that hash through its
  API, not on the file's web page.
- No sets have been formed and no set-level statistic has been computed on
  Upworthy.

**Next**
- The auditor's final answer, then `setlevel-frozen-2` and the run.

## Audit 2 fixes, part 5: a tag that arrives late (2026-12-27)

- The auditor found one more way to lose the run: if GitHub answered before it
  had registered the pushed tag, the script gave up at once. "Not shown" is now
  final only on the last check, after about 50 seconds. 488 tests pass.
- Next: confirmation from the auditor, one review by a model from another
  company, then the freeze.

## Final review before the freeze (2026-12-27)

**Done**
- The auditor confirmed `audit-2-fixed-3` (`c5dabb6`) as ready to freeze.
- GPT-6.3 Astra, a model from another company, reviewed the same commit. It found
  no numerical error in the statistics and four weaknesses in the run's
  safeguards. Both replies are in `docs/audits/`.
- Three of the four are fixed, each with a test that failed before:
  - the raw file's hash is checked again after the dbt rebuild;
  - every run tag's message has a unique id, so two attempts can't make the same
    tag object;
  - the history check uses `--full-history`, so it also finds a report that a
    merge left out.
- 491 tests pass.

**Decisions**
- The fourth, separate fetch and push addresses for `origin`, is checked by hand
  before the run. Checking GitHub again after every successful push would add a
  new way to lose the run.

**Correction**
- Part 4 says that only the tag's own object id shows that it is this run's tag.
  That is true only if each tag is unique: the same commit, author, message and
  second give the same id.

**Checks**
- All tests use made-up data. No sets have been formed and no set-level statistic
  has been computed on Upworthy.

**Next**
- A last look at this change, then `setlevel-frozen-2` and the run.

## Day 16, part 1: the exploratory set-level run (2026-12-27)

**Done**
- The auditor confirmed `audit-2-fixed-4` (`632052b`) as ready to freeze. Tagged
  it `setlevel-frozen-2`.
- Ran the set-level checks once. The run tag `setlevel-run-exploratory` was made
  at 22:57:40 (US Eastern), and the script finished on the first attempt.
- Committed `docs/upworthy_set_level.md` and
  `data/derived/upworthy_set_level_sets.csv` as the script wrote them, before
  discussing the numbers. Recomputing the report from the saved rows gives the
  same shares, φ and φ intervals.

**My prediction, sent at 22:53, before the run**

> - Pooled dispersion (primary): Likely higher than 1% across `before` + `after`
>   combined—most plausibly roughly ~2% to 10% (~4 to 19 flagged sets out of
>   190–191), and possibly higher (~17%–18%) if the excess comes from mild
>   dispersion across every test rather than a small number of broken tests. One
>   segment could still look close to 1% if most of the already-known outliers sit
>   in the other.
> - Imbalance count (secondary): Likely near nominal (0.59%) or modestly higher
>   (~0.5% to 2%, roughly 1 to 4 sets combined) if the excess is concentrated in a
>   few tests or a couple of bad sets, rising closer to ~5% only if mild
>   dispersion affects most tests outside the window.
> - `φ` over complete sets: Likely above 1, probably in the ~1.02 to 1.15 range
>   combined (and up to ~1.25 in the pervasive-dispersion case)—modest compared
>   with `inside`, where 70.0% of tests flagged at `p < 0.001`, though likely above
>   the null noise band (~0.98 to 1.02 across 190 sets).

**Results**

| Segment | Sets | Pooled dispersion | Imbalance count | φ (95% interval) |
|---|---|---|---|---|
| before | 17 | 10 (58.8%) | 2 (11.8%) | 1.69 (not estimable) |
| inside | 52 | 52 (100%) | 52 (100%) | 15.60 (13.48 to 17.78) |
| after | 174 | 9 (5.2%) | 2 (1.1%) | 8.84 (1.05 to 24.58) |

**Against the prediction (before and after combined, 191 sets)**
- Pooled dispersion: 19 sets (9.9%), at the top of the predicted range.
- Imbalance count: 4 sets (2.1%), at the top of the predicted range.
- φ: 8.36, far above the predicted range. One set causes this: set 26 after the
  window has φ = 1,228. This split was not planned, so it is exploratory.

**Next**
- Interpret the results with a clear head: write `docs/upworthy_exploratory.md`,
  then `docs/confirmatory_plan.md`, before the confirmatory split is downloaded.

## Day 16, part 2: could unequal arm shares explain the excess? (2026-12-28)

**Done**
- Wrote `scripts/allocation_sensitivity.py`. It asks how unequal the arm shares
  would have to be, in every test, to give the φ we saw. One arm gets (1 + r)
  times the share of each other arm.
- Added a second question: with that r, how many sets would each check flag?
  This is exploratory, because it was not in the plan.

**My guesses, before running the script**
- r of about 1% for φ = 1.07 and about 3% for φ = 1.69. The script gave 0.95%
  and 3.05%.

**Results**
- after: r = 10.41% would flag every set. Only 5.2% (pooled) and 1.1% (count)
  were flagged, so the same r in every test cannot explain this segment.
- before: r = 3.05% predicts 84.7% and 41.2%. We saw 58.8% and 11.8%, so the
  same r in every test fits poorly.
- after without set 26: r = 0.95% predicts 3.0% and 1.3%. We saw 4.6% and 1.2%,
  so it cannot be ruled out. That does not show it is true.

**Learned**
- φ alone can suggest a wrong story. The flagged shares test that story.
- The non-central chi-square formula is an approximation. It was noticeably off
  for a two-arm test with 2,000 impressions.
- `bool("False")` is `True`, so flags read from a CSV need an explicit check.

**Next**
- Write `docs/upworthy_exploratory.md`, starting with the registered results.

## Day 16, part 3: write-up and confirmatory plan (2026-12-28)

**Done**
- Wrote `docs/upworthy_exploratory.md` (#46). It keeps planned results apart from
  patterns noticed afterwards.
- Wrote `docs/confirmatory_plan.md` and Amendment 7. They fix what counts as
  confirming the excess dispersion outside the window, before the confirmatory
  split is downloaded for analysis.
- Two AI models reviewed the draft plan, and one of them checked the final rule.

**Decisions**
- `before` and `after` get separate verdicts, never one for both.
- The share of flagged sets decides whether there is more dispersion than chance.
  φ only judges size, against 1.10.
- The limits for a large excess, 10% of sets and φ = 1.10, are my judgment.
- If the positive control fails, both verdicts are labelled "not confirmatory",
  permanently.

**What the reviews changed**
- My draft also needed both φ intervals to be above 1. In simulations, that missed
  about half of the faults that hit several sets in a row. The share alone found
  96% to 100% of them, with false alarms below 1%.
- Extreme sets, like set 26, are now listed whatever the verdict.

**Learned**
- An extra condition is not free. It can block real findings without preventing
  false alarms.
- Failing to find an excess does not show that there is none. Ruling out a large
  one needs its own rule.
- With about 4.7 times as many tests over the same dates, 4 sets in a row cover
  about 2 days after the window instead of 11.

**Next**
- Write the code for the confirmatory run, starting with tests for the decision
  rule. The split stays closed until that code is reviewed and tagged.

## Day 17: peeking (2026-12-28)

**Done**
- Added `peeking_false_positive_rate`. It simulates A/A tests that are checked at
  evenly spaced looks and stopped at the first p < alpha.
- Added `peeking_check`. It flags an analysis with more than one uncorrected look.
- 547 tests pass.

**My prediction, before any code**
- 10 looks give a false-positive rate of 19.3%, not the 40% of the shortcut
  1 − 0.95¹⁰. The looks reuse the same data, so they are not independent.

**Results** (A/A tests, 10% baseline, 20,000 users per arm, 100,000 simulations,
alpha = 0.05, seed 1700 + number of looks)

| Looks | False-positive rate | MCSE | Theory |
|---|---|---|---|
| 1 | 5.09% | 0.07% | 5.00% |
| 5 | 14.04% | 0.11% | 14.17% |
| 10 | 19.32% | 0.12% | 19.34% |
| 20 | 24.83% | 0.14% | 24.79% |

- This is a demonstration, not part of the main simulation study. The ADEMP plan
  has 1, 5 and 20 looks, but not 10.

**Learned**
- My first version used the pooled z-test, but the library and the plan use the
  unpooled one. The test did not catch it, because it compared the code with a
  second copy of the same formula. It now compares with `two_proportion_ztest`.
- A correct false-positive rate does not prove that the simulation is correct. The
  number of users and the arm sizes needed their own tests.

**Limits**
- `peeking_check` trusts the number of looks it is given. It cannot find looks that
  nobody reported.

**Correction to Day 16, part 3**
- The code for the confirmatory run is planned for just before Day 31, not next.

**Next**
- Day 18: multiple-testing corrections.

## Day 18, part 1: the multiple-testing rule (2026-12-28)

**Decided before computing any click p-value**
- One comparison is one experiment: a Pearson chi-square test, without continuity
  correction, of whether the click rate is the same in all its arms (packages).
- The main result uses experiments outside the flagged window. Two groups are left
  out before testing, and the number in each is reported: experiments that failed
  the SRM check (p < 0.001), and experiments with fewer than 5 expected clicks in
  any arm, at the experiment's overall click rate.
- The counts are also reported with the SRM failures kept in.
- Bonferroni, Holm and Benjamini-Hochberg all use the 0.05 level. The number of
  tests is the number of experiments actually tested, not only the significant ones.
- The 1,050 experiments inside the window are reported separately, with their own
  correction, as an illustration and not as valid evidence. Only the rule about
  expected clicks applies to them. SRM failures stay in, because most of these
  experiments failed that check.
- The main analysis is repeated 1,000 times on data with no real differences: each
  experiment's clicks are shared out at random among its arms, in proportion to
  impressions. The report gives the average number of false positives without a
  correction, and for each correction, the share of repeats with at least one, with
  its MCSE. That share should be close to 5% or lower.
- A significant result is evidence that click rates differ between packages. It
  does not show which package is best, or whether the headline or the image caused
  it.

**Known when the rule was fixed**
- Outside the window, 18 of 3,823 experiments failed the SRM check (Day 14), and 19
  have fewer than 5 expected clicks in an arm. One of those 19 has no clicks. The two
  groups may overlap.
- Inside the window, 735 of 1,050 failed the SRM check, and 4 have fewer than 5
  expected clicks in an arm.
- The click counts used only each experiment's total clicks. No arms were compared.
- Three AI models reviewed the design. None of them saw any click results.

**Limits known in advance**
- Upworthy's editors watched results and decided when to stop. This is peeking, and
  no multiple-testing correction repairs it.
- The tests assume independent sessions, but one person may be counted twice.
- In shuffled data, the chi-square test gave up to 2.4 times too many p-values below
  Bonferroni's limit when an experiment had 8 arms and 5 expected clicks in each. The
  1,000 repeats measure this error for the real mix of experiments.
- Results that are no longer significant after a correction were not shown to be
  false.

## Day 18, part 2: multiple testing (2026-12-29)

**My predictions, before running the analysis**

Shuffled data, with no real differences:
- About 189.5 of 3,790 experiments are significant without a correction, on average.
- Bonferroni finds at least one in about 4.9% of the 1,000 repeats.

Real clicks, outside the window, as a share of the experiments tested:

| | Range |
|---|---|
| Uncorrected | 20% to 35% |
| Benjamini-Hochberg | 10% to 25% |
| Bonferroni | 3% to 10% |

**Done**
- Added `adjust_pvalues` (Bonferroni, Holm and Benjamini-Hochberg). It matches
  statsmodels.
- Added `scripts/run_multiple_testing.py`. The code was committed (`6e225a7`) before
  it was run, first on shuffled clicks and then once on the real ones.

**Experiments tested**
- Outside the window: 3,786 of 3,823. Of the others, 18 failed the SRM check and 19
  had too few clicks. None did both.
- Inside the window: 1,046 of 1,050. The other 4 had too few clicks.

**Result 1: shuffled clicks, no real differences** (1,000 repeats, seed 20261229)
- On average, 187.1 of 3,786 experiments were significant without a correction
  (4.94%, MCSE 0.45 experiments).
- Share of repeats with at least one false positive: Bonferroni 4.1%, Holm 4.1%,
  Benjamini-Hochberg 4.3% (MCSE 0.6 percentage points each).
- The average is slightly but clearly below 5%. The chi-square test flags too few
  experiments when clicks are few, which is a likely reason.

**Result 2: real clicks**

| Group | Tested | Uncorrected | Bonferroni | Holm | Benjamini-Hochberg |
|---|---|---|---|---|---|
| Outside (main result) | 3,786 | 1,682 (44.4%) | 362 (9.6%) | 367 (9.7%) | 1,292 (34.1%) |
| Outside, SRM failures kept in | 3,804 | 1,692 (44.5%) | 365 (9.6%) | 371 (9.8%) | 1,302 (34.2%) |
| Inside (illustration only) | 1,046 | 506 (48.4%) | 164 (15.7%) | 168 (16.1%) | 407 (38.9%) |

- Benjamini-Hochberg reduced the number of significant results from 1,682 to 1,292
  (77% kept). Bonferroni reduced it to 362 (22% kept).

**My predictions**
- Shuffled data: right for both, within noise for Bonferroni.
- Real clicks: too low for uncorrected (20% to 35%) and Benjamini-Hochberg (10% to
  25%). Bonferroni was inside my range (3% to 10%), near the top.

**What it means**
- Chance alone gives about 187 significant experiments, and there were 1,682. So
  click rates differed between packages in many experiments.
- How many exactly is uncertain. Upworthy's editors watched results before stopping,
  which adds false positives that no correction removes.
- The corrections answer different questions. Bonferroni protects against even one
  false positive in 3,786. Benjamini-Hochberg accepts that up to about 5% of its
  results may be false, on average.
- The higher shares inside the window are not evidence of better packages. Most of
  those experiments failed the SRM check, so their p-values cannot be trusted.

**Learned**
- "Exactly 5 expected clicks" was sometimes rejected because of rounding. Comparing
  whole numbers fixed it.
- My first test against statsmodels compared only values of 1.0 for Bonferroni and
  Holm, so it could not fail. A test needs cases where the two sides can differ.

**Next**
- Day 19: checks for duplicate and missing events.

## Day 19: data-quality checks (2026-12-29)

**Done**
- Added `duplicate_assignment_check`. It finds users assigned to more than one arm.
- Added `orphan_event_check`. It finds events from users who were never assigned.
- Added `duplicate_event_check`. It finds events recorded more than once.
- All three give the counts, the share, and up to 5 example ids to investigate.

**Decision: do not reuse filepulse**
- filepulse checks one table and one column at a time. These checks need two columns
  (user and arm) or two tables (assignments and events).
- It is an app, not a library: it is not on PyPI, installs under the name `app`, and
  would raise the number of installed packages from 3 to 42.
- The idea I keep from it: report counts and examples, not only pass or fail.

**Other decisions**
- One bad user or event is enough to flag an experiment. A team that accepts some
  errors can set `max_share`.
- Duplicate events are found by event id, not by user or time. A second purchase has
  its own id, while a repeated log line has the same one.
- A repeated row for the same user and arm is counted, but never flagged. The user
  still saw only one version.
- Ids must be all text or all whole numbers, and never blank. Otherwise "1" and 1
  would look like two users, and every event could look like an orphan.

**Learned**
- My tests for bad ids passed for the wrong reason: `["u1", True]` was rejected for
  mixing types, not because of `True`. When testing an error, only one thing should
  be wrong.
- A missing id in a CSV file is read as an empty text. My first version counted all
  blank ids as one user in several arms.

- Double logging can create a false win even if it affects both arms equally. With 500
  and 555 conversions from 10,000 users per arm, p = 0.082. If every conversion is
  logged twice, p = 0.011.
- Read `git diff --stat` before committing. An old copy of this file from my downloads
  folder deleted 459 lines. It never reached GitHub.

**Limits**
- The checks do not look at time, so an event before its user's assignment is not
  found.
- They cannot find events that were never recorded.
- Without event ids, a double-logged event cannot be told apart from a real second
  one.

**Next**
- Day 20: planted failures in the simulator, and release v0.2.0.

## Day 20: planted failures and release 0.2.0 (2026-12-29)

**Done**
- The simulator can now plant four failures, each with a severity:

| Failure | Setting | Check that finds it |
|---|---|---|
| Broken allocation | `treatment_loss` | `srm_check` |
| Correlated assignment | `cluster_size` | `pooled_dispersion_check` |
| Peeking | `n_looks` in `peeking_false_positive_rate` | `peeking_check` |
| Duplicate events | `duplicate_rate` in `simulate_conversion_log` | `duplicate_event_check` |

- Wrote Amendment 8 before the code for the conversion log, as the ADEMP plan asks.
- Released version 0.2.0.

**Decisions**
- Lost users come only from treatment users who did not convert, as the plan says. This
  makes the treatment rate look better than it is. Losing users at random would only
  make the arm smaller.
- `count_dispersion_test` is deprecated. `pooled_dispersion_check` does its job for any
  number of arms, and the old test can mistake a steady loss for clumping when
  experiment sizes vary.
- `countblock`, `setformation` and `segmentsummary` are internal, but I will only rename
  them after the confirmatory run. The run script uses them, and that run should use the
  same tested code as the exploratory one.

**Learned**
- With the same seed, a healthy and a broken experiment should differ only in what was
  planted. That one test catches most accidental changes.
- My first tests used names from an old version of the simulator, so all of them failed
  with `TypeError`. Read the current code before writing tests for it.

**Next**
- Days 21 to 25: the simulation study.

## Cleanup before Day 21 (2026-12-29)

**Done**
- README: three findings, each with a link to its report.
- Two new pages: `docs/multiple_testing.md` (Day 18) and `docs/peeking.md` (Day 17). The
  results are the same as in this devlog.
- Tests, in a separate PR: every mechanism with five arms as well as two, a p-value near
  1e-28 that fails if `chi2.sf` is replaced by `1 - cdf`, and limits for Katz coverage
  that can fail. The old Katz assertion could not.
- The changelog was already updated for 0.2.0.

**Correction to Day 15b, part 2**
- I wrote that my predictions held. That is not exact. I predicted a count rate below 1%
  for mechanism 8, and with drawn arms it was 1.02%, which is within one MCSE of 1%. The
  other predictions held.

**Decisions**
- The README says that the check flags a known failure, not that it discovered one. The
  archive's authors probably found that period by looking for imbalance.
- The README also gives the result before that period (10 of 17 sets), not only the
  smaller one after it (9 of 174).
- The README says that AI models did the audits.

**Learned**
- Changing a tolerance from absolute to relative was not enough to catch `1 - cdf`. The
  test also needed a very small p-value.

**Next**
- Update the Scope of Work. It is the last item on the "later PR" list.
- Write the second ADEMP plan, before the main runs of the first one, so that their
  results cannot influence it.

## Second ADEMP plan, part 1 (2026-12-29)

**Done**
- First half of `docs/ademp2.md`: aims, scenarios, estimands, predictions and the results
  already seen. It was merged as a draft (#60), with a status line saying that nothing
  may run until the plan is complete.

**Decisions**
- 26 scenarios in six blocks, each changing one thing at a time. My first version crossed
  every setting and had 58.
- Realistic effects from Upworthy wait for Day 29, in one extra relative-lift scenario.
  This needs Amendment 9 in the first plan.
- Predictions from formulas go in the plan, so the results can be compared with them.

**Learned**
- A 50/50 A/A test can hide the effect of heavy tails, because the skew of the two means
  cancels. An unequal split shows it.
- A split that differs by segment can create a false effect while the totals look
  balanced, so `srm_check` on the totals does not see it.
- Rejecting "no effect" during a novelty spike is not a type I error. The test answers a
  different question.

**Next**
- Part 2: methods, performance measures, number of replications, pass rule and seeds.
  Then Amendment 9, and merge before any simulation code.

## Second ADEMP plan, part 2 (2026-12-29)

**Done**
- Completed `docs/ademp2.md`: methods, measures, 8,000 tests per scenario, the rules for
  judging the results and the seeds (master seed 20261230, never used in tests).
- Amendment 9 in the first plan. It also lists the Day 17 peeking results, which no
  amendment had recorded.
- A note in the Audit 1 file saying that Claude did the audit.
- Three reviews by AI models in other chats, using formulas only. All confirmed the
  predictions. Fixed after them: which predictions are exact, approximate or only
  expected; independence of session counts; daily arrivals in the novelty block; the
  intended split in the segments block; what tests may run before the study; the pass rule
  as whole counts; and low coverage as a condition for every expected failure.

**Decisions**
- The bootstrap uses 2,000 resamples instead of 10,000, and scenario 7 is checked with
  both. The number of tests stays at 8,000.
- Each check (method, scenario and true value) is labelled in advance: 29 expected to
  pass, 20 expected to fail and 6 measured only.
- A predicted share holds if the result is within 2 points.
- Regression adjustment uses HC2 standard errors.

**Learned**
- Two interchangeable arms make the misses equal on both sides. They do not make the
  type I error 5%.
- A rounded limit can change a verdict: 7,539 of 8,000 passes the exact rule and fails
  "94.24%". Writing the rule as counts leaves no choice.
- Fewer resamples make a percentile interval slightly too narrow, and more simulated
  tests do not fix that. At 2,000 resamples the loss is about 0.1 points of coverage.
- One scenario can pass against one true value and fail against another, so the label
  belongs to the check and not to the scenario.
- Unequal variances do not always make classical OLS standard errors wrong. In Block F
  they come out about right, because both segments have the same size and equally uneven
  splits. HC2 does not depend on that.

**Next**
- Day 21: extend the simulator for the first plan's 270 scenarios, then a timing pilot.

## Day 21: simulation grid and resumable runner (2026-12-29)

**Done**
- `config/grid.yaml` describes the five blocks of the first ADEMP plan, and `load_grid`
  expands it into 270 scenarios. It checks the computed effects against the plan's table.
- `run_grid` gives each scenario its own random stream, stores every replication in
  DuckDB and skips finished scenarios.
- `config/grid_tiny.yaml` (10 scenarios) tests it from end to end with seed 1.
- Added PyYAML and duckdb to the dev group. No scenario was run with the plan's seed.

**Decisions**
- 135 scenarios can run today (K = 1 and rho = 0). The runner rejects the others before
  it opens the database.
- A scenario's replications and its row in `scenarios` are written in one transaction.
- A results file is only resumed with the same seed, replications, git commit, Python,
  NumPy and SciPy, and the same settings for every finished scenario.

**Learned**
- A test that counts scenarios per block passes with wrong factor levels.
- A rerun that recomputes everything gives the same numbers, so the test must also check
  what was run.
- A crash test has to fail during writing, not during simulation.
- The settings check has to cover every finished scenario before the first write.

**Next**
- A command line with a `--smoke` mode that reads the git commit from a clean tree.
- A test for the analysis columns, and a decision on how to keep the final results.
- A session for the missing simulator work (peeking with effects and loss, outcome
  correlation), between Day 21 and Day 22.
- Before the combined block: an amendment on whether whole clusters enrol at one look.
- Before the timing pilot: an amendment that gives it its own seed.

## Day 21, part 2: command line for the simulation runner (2026-12-30)

**Done**
- `scripts/run_simulation.py` has two modes. `--smoke` runs the tiny grid with seed 1.
  `--main-run` uses the plan's seed and 8,000 replications, and only from a clean `main`.
- The runner prints one line per stored scenario and no results.
- A test now recomputes every stored analysis column from the stored counts.
- No scenario was run with the plan's seed.

**Decisions**
- Final results: attach the DuckDB file to a GitHub Release, commit its SHA-256 and run
  details, and keep a second copy outside the project folder.
- A run can only be resumed from the same commit, so no pulls or commits in that folder
  between restarts.

**Learned**
- A test that compares a constant with itself cannot catch a wrong value.
- A command-line test needs fakes for every mode, or a broken parser could start the
  real run.

**Next**
- A session for the missing simulator work (peeking with effects and loss, outcome
  correlation), then Day 22: performance measures and their MCSE.
- Before the combined block: an amendment on whether whole clusters enrol at one look.
- Before the timing pilot: an amendment that gives it its own seed. The pilot should also
  time the DuckDB inserts.

## Amendment 10 (2026-12-30)

- Wrote Amendment 10 to docs/ademp.md before any peeking or correlation code:
  look timing, whole-cluster enrolment, draw order, what is read at the
  stopping look, and non-finite analyses.
- A separate review found that the first draft wrongly said no performance
  result had been seen for scenarios 1–270, and left several choices open.
  Both were fixed before the commit.
- Next: simulator support for peeking with effects and loss, then outcome
  correlation. Draws for the 135 runnable scenarios must not change.

## Peeking in the runner (2026-12-30)

- Added simulate_peeking_experiment and connected it to the runner: scenarios
  with K > 1 use it, and each row stores stopping_look and nonfinite_looks.
- K > 1 with loss or clusters is rejected, so nothing is silently ignored.
- 189 of 270 scenarios are now runnable. Draws for the earlier 135 are unchanged.
- Next: outcome correlation (ρ > 0), then the combined block.

## Outcome correlation (2026-12-30)

- simulate_binary_experiment takes rho: each cluster draws its own rate from a
  Beta distribution, then Binomial conversions. With rho = 0 the draws are
  unchanged.
- Tests pin the old counts, replay the new draw order and check the variance
  against the design effect 1 + (m - 1) rho.
- Next: pass rho through the runner, then the combined block.

## Correlation in the runner (2026-12-30)

- The runner passes rho to the simulator for one-look scenarios, so 243 of 270
  scenarios are runnable. K > 1 with rho, loss or clusters is still rejected.
- Moved the runnable count to one test file.
- Next: the combined block (peeking, clusters, rho and loss together).

## Combined block simulator (2026-12-30)

- simulate_peeking_experiment takes cluster_size, treatment_loss and rho. Loss
  comes from new treatment non-converters with probability
  treatment_loss / (1 - p1), as in Amendment 10. With the defaults the draws are
  unchanged.
- Next: connect it to the runner so all 270 scenarios are runnable, then the
  amendment giving the timing pilot its own seed.

## All 270 scenarios in the runner (2026-12-31)

- The runner passes cluster_size, treatment_loss and rho to the peeking
  simulator, so all 270 scenarios run. Removed the runnable gate.
- Added MAIN_RUN_ENABLED = False, so --main-run refuses until Audit 3 is done.
- Next: the amendment giving the timing pilot its own seed, then the pilot.

## Amendments 11 and 12: the timing pilot (2026-12-31)

- Amendment 11 gave the pilot its own seed. It was merged before review.
- Two AI reviews then found that the timed interval was undefined, that times
  per scenario would hint at early stopping, and that interrupted pilots were not
  covered. Amendment 12 fixes these before any pilot code or run.
- Next: the pilot mode in the runner, then the pilot.

## Day 22: performance measures (2026-12-31)

- Added `performance.py`: bias, empirical SE, coverage, rejection rate and
  check-flag rates, each with its Monte Carlo standard error.
- A non-finite p-value never rejects; a missing interval never covers; a zero
  standard error counts as both.
- SRM flags are labelled false alarm, detection or firing rate by cluster size
  and loss. Peeking flags are 0 or 1 by construction.
- Added `scripts/summarize_simulation.py`. The pooled z-test is reported only
  for type I error in the core block. The command line accepts only the main
  study's database.
- Tested on made-up rows only. No scenario results were computed or read.
- Next: pilot mode in the runner (Amendment 12).

## Pilot mode in the runner (2027-01-01)

- Added `--pilot` to `run_simulation.py`, following Amendments 11 and 12: one
  timer around one `run_grid` call, all 270 scenarios at 100 reps.
- The pilot file and its `.wal` are deleted before and after every attempt,
  without being queried. A run that does not return all 270 is rejected.
- `PILOT_RUN_ENABLED` is False until Audit 3 passes.
- Tests replace `run_grid`, so no pilot has run and seed 20270101 has not been
  drawn from.
- Next: Day 23, checking the simulator against known math.

## Day 23: the simulator against known math (2027-01-01)

- Compared the means and variances of the generated counts with theory, using
  20,000 draws per setting, for the single-look simulator and one peeking batch.
- Settings are outside the grid. No type I error, coverage, power or detection
  rate was computed.
- The counts agree with theory: cluster assignment, the design effect under
  correlation, and loss that removes only treatment non-converters.
- Not covered: the peeking stopping rule, which the replay tests check draw by
  draw.
- Next: Audit 3, before the pilot.

## Amendment 13: the MCSE in the pass rule (2027-01-01)

- Amendment 1 did not say which MCSE its pass rule uses. It now uses the
  nominal level: 347 to 453 rejections for type I error and 7,540 to 7,660
  covering intervals for coverage, out of 8,000.
- An AI review in another chat said to merge after fixes: state z and the
  counts, say that the plan points both ways, cover the count-only rule and
  add pointer notes. All were made.
- Written before any code that applies the rule, and before any pilot or main
  run.
- Next: pass/fail verdicts and non-finite look counts in the summary script.

## Pass rule and non-finite looks in the summary (2027-01-01)

- Core cells now get a pass or fail verdict for coverage, and core null cells
  for type I error too, following Amendment 13.
- The summary reports, per scenario, how many replications had a non-finite
  look and how many such looks there were.
- Added a test that writes the CSV, so a missing column cannot surface after the
  main study.
- Tested on made-up rows only. No scenario results were computed or read.
- Next: Audit 3.

## Audit 3 and Amendment 14 (2027-01-01)

- Audit 3 reviewed `366863c`: no critical findings and no simulator error, 6
  important and 7 minor. Verdict: ready after listed fixes.
- A sample of 7 surviving planted bugs was replanted and all survived.
- Amendment 14 says how the main run is resumed, rerun and reported, and defines
  "analysis code". A review by the same model as the auditor said to merge after
  fixes, so it was not an independent second opinion.
- Changed from the review: the run uses its own clone instead of resetting
  `main`, and summary options for partial files wait until needed.
- Next: fix the run guard and the pilot timing output (findings 1, 7 and 11).

## Run guard and pilot timing (2027-01-01)

- Fixed Audit 3 findings 1, 7 and 11.
- Pilot and main runs now stop if the library was imported from outside this
  checkout's `src`, if a file is marked assume-unchanged or skip-worktree, if
  GitHub cannot be reached, or if the commit is not on GitHub's `main`.
- A failed delete of the pilot file now warns and keeps the timing. An
  incomplete pilot prints no estimate.
- The pilot also prints the date and processor, and a reminder to record memory.
- Tests use a temporary Git repository with a folder standing in for GitHub. No
  pilot or main run.
- Next: missing tests (findings 3 and 4).

## Missing tests from Audit 3 (2027-01-01)

- Fixed findings 3 and 4. Tests only; no code changed.
- The analysis columns are now checked for one scenario each from the core,
  peeking and combined blocks, against a fresh calculation from the stored counts.
- The plan's seed is pinned, and resume is tested against a changed Python,
  NumPy or SciPy version.
- Planted bugs for both findings were caught. One gap remains: an SRM flag that
  is always False in the peeking block alone would pass.
- No pilot or main run. Test runs use seed 1.
- Next: the summary (findings 5, 6 and 9).

## Scenario columns and missing intervals in the summary (2027-01-01)

- Fixed the first part of Audit 3 finding 5.
- Every row of `performance.csv` now describes its scenario, so SRM false-alarm
  rates with K = 1, 5 and 20 can be separated, as Amendment 10 requires.
- The coverage row now counts missing intervals instead of always showing 0.
- Tested on made-up rows only. No scenario results were computed or read.
- Next: record which run and which code produced the file.

## Scenario check before the summary (2027-01-01)

- Fixed Audit 3 finding 9.
- `check_main_run` now requires exactly the grid's scenario IDs, each with the
  grid's settings, instead of only counting 270.
- It compares settings the same way the runner does on resume.
- Tested on made-up rows only. No scenario results were computed or read.
- Next: record which run and which code produced `performance.csv`.

## Run record in the summary (2027-01-02)

- Finished Audit 3 finding 5.
- Every row of `performance.csv` now records the run's master seed, commit and
  Python, NumPy and SciPy versions, the SHA-256 of the results file and the
  commit of the summary code.
- The summary now needs clean code on GitHub's `main`, and refuses to hash a
  results file that has a `.wal` beside it.
- Tested on made-up rows only. No scenario results were computed or read.
- Also blocked local commits on `main` with a pre-commit hook.
- Next: stronger summary tests (finding 6).

## Stronger summary tests (2027-01-02)

- Fixed Audit 3 finding 6. Tests only; no code changed.
- Hand-calculated values now pin bias, empirical SE, coverage, power and SRM
  rates with their MCSEs, the four SRM labels, the pooled test's threshold and
  MCSE, and the values written to the CSV.
- The planted bugs from the audit are caught.
- Tested on made-up rows only. No scenario results were computed or read.
- Next: the documents (finding 13).

## Documents from Audit 3 (2027-01-02)

- Fixed the parts of finding 13 that are in the repo: the CHANGELOG now lists what
  changed since 0.2.0, and `adjust_pvalues` says "below alpha", as the code that
  counts significant tests does. No behaviour changed.
- The Scope of Work is outside the repo and still needs its amendment count and
  its wording about detection rates for the data-quality checks.
- No pilot or main run.
- Next: a short re-check by an auditor, then the pilot.

## Audit 3 re-check and Amendment 15 (2027-01-02)

- Three AI reviews of `903d248`: GPT 6.3 Astra, Claude Opus 5.6 in a new chat, and
  the Audit 3 chat, which is not independent. All said ready after listed fixes,
  with no critical findings and no statistical error.
- Gaps found: the guard trusts whatever `origin` points to and does not check
  package versions; the branch and clean-tree checks lost their working test; SRM
  and K = 20 test gaps; cases Amendment 14 does not settle.
- Amendment 15 settles those cases. A run that cannot finish from its own commit
  is rerun in full, and a version change repeats the pilot.
- No pilot or main run.
- Next: guard and runner fixes, then tests, then the summary's one-step write.
