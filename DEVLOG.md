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

 git add DEVLOG.md
>> git commit -m "docs: add day 8 devlog entry"
>> git push
[WARNING] Unstaged files detected.
[INFO] Stashing unstaged files to C:\Users\Josue\SaaS_Projects\filepulse\.pre-commit-cache\patch1797569174-55844.
trim trailing whitespace.............................(no files to check)Skipped
fix end of files.....................................(no files to check)Skipped
check yaml...........................................(no files to check)Skipped
check toml...........................................(no files to check)Skipped
check for added large files..........................(no files to check)Skipped
check for merge conflicts............................(no files to check)Skipped
ruff check...........................................(no files to check)Skipped
ruff format..........................................(no files to check)Skipped
[INFO] Restored changes from C:\Users\Josue\SaaS_Projects\filepulse\.pre-commit-cache\patch1797569174-55844.
On branch feat/day08-bootstrap
Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
        modified:   CHANGELOG.md
        modified:   src/experimentguard/__init__.py

no changes added to commit (use "git add" and/or "git commit -a")
fatal: The current branch feat/day08-bootstrap has no upstream branch.
To push the current branch and set the remote as upstream, use

    git push --set-upstream origin feat/day08-bootstrap

To have this happen automatically for branches without a tracking
upstream, see 'push.autoSetupRemote' in 'git help config'.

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
