# ExperimentGuard: Audit 3

Done by an AI model in a separate chat on 2027-01-01, on commit 366863c. The
text below is the report as received; only headings and tables are formatted.

I found no critical errors and nothing wrong in the simulator. There are 6 important and 7 minor findings. They concern how the run is protected, a gap in the plan, the summary file and the tests.

I followed your rules:

I used no reserved seed, did no pilot or main run, and computed no rates.

One script of mine set PILOT_RUN_ENABLED to True, with run_grid replaced.

My own checks used off-grid settings or made-up rows.

## What I checked, in your order

| Area | Result |
|---|---|
| 1. Simulator | My replay, written from Amendments 1 and 10, matched in all 18,000 replications at six off-grid settings. That covers draw order, stopping look and non-finite looks. Count means and covariances agree with a separate user-by-user simulation. One early 3.1 SE gap did not recur with five times the draws and new seeds. |
| 2. Runner | All 270 scenarios match a grid I rebuilt from the plan. Scenario k uses child k − 1. After five hard kills and five Ctrl-C stops, resumed runs matched uninterrupted ones exactly. Nothing in the code deletes or overwrites main results. |
| 3. Analysis | Every measure and MCSE matched a separate calculation on made-up rows. The pass limits are 347–453 and 7,540–7,660. |
| 4. Statistics | 3,200 stored rows matched recomputed estimates, intervals, p-values (pooled and unpooled) and SRM results, including 503 rows with a zero standard error. |
| 5. Tests | All 831 pass. I planted 34 bugs, some of them harmless, and ran the 220–270 tests covering this code. All 6 simulator bugs were caught, but 19 of the others survived (findings 3, 4 and 6). |
| 6. Reproducibility | The lockfile installs cleanly and includes Windows wheels. Storing 8,000 rows costs 80 times as much as storing 100, so the pilot's estimate is fair for storage. |
| 7. Scope and plan | See findings 2, 5 and 13. |

## Critical

None.

## Important

### 1. The guard does not check which library runs, or that the commit is on GitHub

Where: scripts/run_simulation.py:440-447

Why it matters: run_info could name a commit that did not produce the results. This is Audit 2, finding 2. It was fixed in run_set_level.py:311 but not carried over here.

Case: I ran the guard from a clean main with another checkout's library, edited to stop at p < 0.10. It returned 366863c without complaint. It also accepted an unpushed local commit, and an edit hidden with git update-index --assume-unchanged. The tests never run the real git commands.

Status: reproduced. Blocks: pilot and main run. Amendment: no.

### 2. The plan has no rule for a main run that cannot resume, or for a bug found afterwards

Where: docs/ademp.md:1236-1239 covers only pilots; run_simulation.py:231, 469-483

Why it matters: a fix at scenario 200 changes the commit, so the file is refused. The only way forward is to delete it and start again, and nothing says whether that is allowed or what must be disclosed. The second plan has such a rule (ademp2.md:396-398).

Case: with off-grid scenarios, a new commit was refused. After I deleted the file, the same call ran from the start with no warning.

Status: reproduced. Blocks: main run only. Amendment: yes.

### 3. Most analysis columns are untested for the 81 scenarios with K > 1

Where: tests/test_run_grid.py:359 uses only one-look scenarios; tests/test_run_grid_peeking.py:143 checks only the SRM p-value and the peeking flag

Why it matters: these are the peeking and combined blocks. The code is correct today, and the stored counts would let you recompute these columns.

Case: each of these bugs, applied only when K > 1, passes every test:

a standard error of 0.5

a p-value of 1.0

a wrong lower confidence limit

an SRM flag that is always False

a peeking flag that is False in the combined block

Status: reproduced. Blocks: neither. Amendment: no.

### 4. No test protects the plan's seed or the version check on resume

Where: tests/test_run_simulation_cli.py:9, 188; tests/test_run_grid.py:212; run_simulation.py:37, 231

Why it matters: a wrong seed cannot be repaired afterwards, and check_main_run would accept it because it reads the same constant. You will edit line 41 of this file to enable the run.

Case: changing the seed to 20261216 passes every test, because they only check that it differs from the smoke seed. Ignoring Python, NumPy and SciPy versions on resume also passes. Both are correct at this commit.

Status: reproduced. Blocks: main run only. Amendment: no.

### 5. performance.csv does not separate what the plan says to report separately

Where: scripts/summarize_simulation.py:31-42, 199, 204

Why it matters: Amendment 10, change 7 reports SRM false alarms for K = 5 and K = 20 apart from K = 1. All three get the role false_alarm, and the file has no block, K, n or p₀ column. It also lacks the commit, versions and seed that ademp.md:434 asks of each results file.

Case: filtering on false_alarm mixes 27 core scenarios with 54 peeking ones. Separately, the coverage row always reports n_nonfinite = 0. With 20 missing intervals in made-up rows it still said 0, although all 20 counted as misses.

Status: reproduced. Blocks: neither, because the file can be regenerated. Fix it before you see any result. Amendment: no.

### 6. The summary tests miss swapped or wrong measures

Where: tests/test_summarize_simulation.py:78-381

Why it matters: the published table could be wrong while every test passes.

Case: these all survive:

bias and empirical SE swapped

a coverage MCSE of 0

clustered scenarios labelled as detection or false alarm instead of firing

the pooled z-test judged at 0.02 instead of 0.05

The CSV test checks only the header and that rows exist.

Status: reproduced. Blocks: neither. Amendment: no.

## Minor

### 7. A locked file can lose a valid pilot's time

Where: run_simulation.py:487-490, 522, 531

Why it matters: the file is deleted before the time is printed. By Amendment 12, change 5, that pilot is valid and may not be repeated.

Case: I made the delete raise the Windows "file in use" error. pilot_run stopped, printed no time and left the file behind. If run_grid itself had failed, this error would be reported on top of the real one.

Status: reproduced with a simulated error. Blocks: pilot. Amendment: no.

### 8. Enabling either run breaks the test suite

Where: tests/test_run_simulation_cli.py:141; tests/test_run_simulation_pilot.py:65

Why it matters: both tests assert that the flags are False, so CI fails on the exact commit that each run uses. The Scope requires CI to pass on every push.

Case: committing PILOT_RUN_ENABLED = True to main, which the clean-tree check requires, fails line 65.

Status: read only. Blocks: pilot and main run, in practice. Amendment: no.

### 9. check_main_run counts scenarios but does not identify them

Where: summarize_simulation.py:85-110

Why it matters: it matters most if the run is split and merged, when 1–270 must each appear once.

Case: a made-up file with IDs 2–271, all with the same settings and no replications, passes. A missing-rows check later would stop that file, but not wrong IDs or settings.

Status: reproduced. Blocks: neither, unless you split the run. Amendment: no.

### 10. Results on Windows and Linux are not shown to match

Where: tests/test_simulate_correlation.py:9, 43; .github/workflows/ci.yml; run_simulation.py:213-220

Why it matters: fixed expected counts exist only for ρ = 0. CI runs only on Ubuntu, while the devlog suggests you use Windows. The operating system is not stored, so a resume on another machine is accepted.

Case: Beta draws use the platform's math library. One rounding difference could shift the rest of a scenario's stream, and the ρ > 0 tests would still pass because they replay the same NumPy calls.

Status: read only. Blocks: neither. Amendment: no.

### 11. The pilot does not print everything the DEVLOG must record

Where: run_simulation.py:531-540; Amendment 12, change 2

Why it matters: the date, CPU model and memory are missing, so you need to note them by hand.

Case: the printed lines cover the operating system, core count, versions and commit only.

Status: read only. Blocks: neither. Amendment: no.

### 12. "Analysis code" in the pilot-repeat rule is unclear

Where: docs/ademp.md:1231-1234

Why it matters: it could mean only the code that run_grid calls, or the summary script too.

Case: fixing finding 5 after the pilot might force a second pilot. Fixing everything first avoids the question.

Status: read only. Blocks: neither. Amendment: only if you want to define the term.

### 13. Documents disagree with the plan or the code

Where and case:

Scope line 181 wants detection and false-alarm rates for every check, but Amendments 8 and 9 exclude the three data-quality checks.

Scope line 65 says seven amendments; there are thirteen.

CHANGELOG.md:8 lists nothing since 0.2.0, although simulate_binary_experiment gained rho.

multipletesting.py:18 says "at most alpha", while run_multiple_testing.py:160-163 uses <.

Why it matters: the first one is an acceptance item that cannot be met as written.

Status: read only. Blocks: neither. Amendment: no; update the Scope.

## What I did not check

Anything on Windows itself, or the CI results on GitHub.

Real draws from the reserved seeds, the full run time, or how any method performs on scenarios 1–270.

The scripts for multiple testing and allocation sensitivity on real data. I checked their formulas on made-up numbers, and they matched SciPy, statsmodels and an exact enumeration.

Code unchanged since setlevel-frozen-2, except proportions.py and srm.py; for the rest I only ran the tests.

The Upworthy reports and the confirmatory plan. I read the second ADEMP plan only for shared rules.

Whether the "results seen" statements are complete, which the repository cannot prove.

## Verdict

Ready after listed fixes.

Before the pilot: findings 1, 7 and 8.

Before the main run: also findings 2 (with its amendment) and 4.

Before you open any result: findings 3, 5, 6 and 9.

I recommend fixing all of these before the pilot, so that no later code change forces you to repeat it.
