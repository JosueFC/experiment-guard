# ExperimentGuard: re-check of the Audit 3 fixes

Three AI reviews of commit 903d248, made on 2027-01-02. Each text is as received.

## Review 1: GPT 6.3 Astra, new chat

Given the re-check prompt.

~~~~text
ExperimentGuard — Audit 3 re-check
Commit reviewed: 903d248
Previous audit: 366863c

Verdict: Ready after listed fixes.

The original fixes are substantial. I found no new statistical calculation error in the code I reviewed. However, the run guard still accepts some code that differs from the named commit, and Amendment 14 contains unresolved cases that could leave you unable to follow the registered procedure.
Severity	Findings
Critical	0
Important	5
Minor	4
What I verified
- Retrieved the selected source files from the requested commit and verified their Git blob hashes.
- Ran 146 targeted tests, all passing, with the relevant locked NumPy, SciPy, DuckDB, PyYAML and pytest versions.
- Planted calculation, provenance, validation and guard bugs in isolated test processes.
- Tested the guard against temporary Git repositories.
- Tested interrupted-run and summary workflows using made-up databases.
I used no reserved seed for a simulation or trial, ran neither study nor timing pilot, and computed no prohibited scenario performance measures. Both committed run flags remain False. I made no changes to the repository.
1. Reassessment of the original findings
Audit 3 finding	Assessment	Evidence
1. Run guard	Partially fixed	Original cases caught. Two additional bypasses reproduced.
2. Main-run rules	Partially fixed	Amendment 14 exists, but has unresolved recovery cases.
3. K > 1 analysis columns	Improved	All five original planted bugs caught. Two narrower mutations survived.
4. Seed and version checks	Fixed	Wrong seed and omitted Python, NumPy and SciPy checks caught.
5. Summary contents	Fixed	Scenario metadata, missing intervals and provenance verified.
6. Summary tests	Fixed	Wrong measures, MCSE, SRM labels and pooled threshold caught.
7. Failed pilot deletion	Fixed for the reported case	Mocked deletion failure preserves timing.
8. Enabling flags breaks CI	Acknowledged	Both assertions still fail when flags are enabled.
9. Scenario identity	Fixed	Shifted IDs and altered settings rejected.
10. Cross-platform reproducibility	Accepted limitation	Same-machine rule reduces exposure.
11. Pilot metadata	Partially fixed	CPU field can be empty.
12. Analysis-code definition	Fixed for the examples raised	Summary-only corrections are explicitly separated.
13. Documentation	Fixed within the reviewed repository files	Changelog and docstring corrected. External Scope remains outstanding.
2. Important findings
I1. The guard can accept stale executable code
Reproduced — Blocks pilot and main run — Amendment: No

scripts/run_simulation.py:442–487

The guard verifies the package location and Git working tree. It does not establish that Python executed the source currently on disk.

I reproduced the following case in a disposable checkout.
1. Changed the peeking stopping threshold from 0.05 to 0.10.
2. Imported the changed code, creating Python bytecode.
3. Restored the original source, preserving the timestamp and file size used by the bytecode cache.
4. Started another Python process.
5. Called the guard.
The guard returned the clean commit hash. The loaded simulator still contained the 0.10 threshold.

No experiment was run.

This requires a particular cache condition, but its consequence is serious. Discovering it after the study could require a full rerun.

Recommendation: Use a dedicated fresh clone and a fresh bytecode-cache location for each run invocation. Verify the imported simulation and analysis modules individually. Do not rely on -B alone, since it prevents writing bytecode but can still permit reading existing caches.
I2. The guard does not establish that origin is GitHub
Reproduced — Blocks pilot and main run — Amendment: No

scripts/run_simulation.py:475–487

I configured a temporary repository with its own directory as origin.

The guard accepted it and returned its commit hash, although that commit had never been pushed to GitHub.

The original unpushed-commit test works when origin is trustworthy. The implementation assumes that condition.

Recommendation: Check the effective remote against the intended repository, supporting the expected HTTPS and SSH forms. Keep the existing ancestry check because it correctly permits resuming an older commit already merged into main.
I3. Amendment 14 requires reporting results it may forbid reading
Only read, with the associated database rejection reproduced — Blocks main run — Amendment: Yes

docs/ademp.md:1366–1397

Changes 5, 9 and 10 do not settle the same recovery case.

Suppose the first run:
- Completes 180 scenarios.
- Encounters a bug requiring a new commit.
- Is abandoned and archived.
- Is replaced by a complete second run.
Change 9 requires comparison of every completed scenario from the earlier run. Change 10 prohibits reading replication values until all 270 scenarios are stored.

The abandoned database will never contain 270 scenarios. The wording does not say whether completing the replacement run unlocks the earlier file.

There is a second problem. Change 5 permits abandonment of an unreadable database, but change 9 still requires reporting its differences.

The summary validator also rejects an incomplete set of scenario IDs, which I reproduced with made-up rows.

Recommendation: Specify explicitly that:
- Earlier files may be examined after the replacement run is complete and its hash recorded.
- Only recoverable, completed scenarios are compared.
- Unrecoverable results are disclosed as unavailable.
- Archived databases and WAL files are preserved before any recovery attempt, with recovery performed on copies.
This is the most important remaining amendment issue.
I4. A failed first summary can leave Amendment 14 impossible to follow literally
Only read, with the normal correction workflow reproduced — Blocks main run — Amendment: Yes

docs/ademp.md:1405–1410
scripts/summarize_simulation.py:342–352

Change 12 requires committing the earlier performance.csv before correcting summary code.

Consider a summary bug that raises an exception while calculating scenario 150. The script calculates all rows before opening the output file.

There is no earlier CSV to commit.

Change 10 nevertheless says running the summary script counts as seeing results. Change 12 consequently requires reporting both versions, although the first version produced no complete report.

An interruption during CSV writing creates a related problem because it can leave a partial file.

Recommendation: Distinguish three cases in the amendment.
First summary outcome	Required treatment
Complete CSV	Preserve and commit it before correction.
Partial CSV	Preserve it as an incomplete artifact and document the failure.
No CSV	Record the failed attempt, code commit, database hash and error.
In the last two cases, report whatever earlier output actually exists.

Writing the completed CSV atomically would also reduce this risk.
I5. A readable but incomplete database can be treated as complete on resume
Reproduced — Blocks main run — Amendment: Yes for recovery rules

scripts/run_simulation.py:317–338
scripts/summarize_simulation.py:152–170
scripts/summarize_simulation.py:199–215

I constructed a made-up database with two scenario records. One had its expected four replications. The other had none.
Check	Outcome
Resume	Skipped both scenarios
Scenario validation	Passed
Summary	Failed because the second scenario had zero rows
Normal transaction handling should prevent this during ordinary interruptions. The problem concerns damaged or otherwise inconsistent files.

The current amendment explicitly covers unreadable files. It does not clearly classify this readable but internally inconsistent file.

Recommendation: Before declaring completion, validate replication counts and replication IDs using metadata-only queries. Require the expected number of rows and the complete replication-number range for each scenario.

Amendment 14 already permits row counts. Clarify how an integrity failure is handled before reading analysis values.
3. Minor findings
Finding	Evidence and concrete case	Blocks	Amendment
M1. K = 20-specific calculation bugs survive	Reproduced. tests/test_run_grid_combined.py:93–105. Setting the standard error to 0.5 only at K = 20 survived. All 28 runner-grid tests passed with this and the known peeking-only SRM mutation present.	Neither	No
M2. DuckDB version is absent from resume validation	Reproduced with simulated version change. run_simulation.py:215–229. Changing the reported DuckDB version did not prevent resume. Amendment 14 requires version restoration.	Neither if checked manually	No
M3. Windows Git decoding can reject legitimate runs	Reproduced with Windows-style decoding on Linux. run_simulation.py:435–439. A successful Git fetch containing a Unicode remote path raised UnicodeDecodeError under CP1252.	Neither with a verified environment	No
M4. CPU identification can be empty	Reproduced. run_simulation.py:578–585. platform.processor() returned an empty string in my environment. On Windows it may also provide a generic processor identifier.	Neither	No
For M1, add a K = 20 scenario to the exact-column test and use a controlled positive SRM case in the peeking block.

For M4, record the actual processor model and memory manually before starting the pilot.
4. Mutation-testing results
These are the results of deliberately introducing errors in isolated processes.
Planted bug	Result
K > 1 standard error fixed at 0.5	Caught
K > 1 p-value fixed at 1	Caught
K > 1 incorrect lower interval	Caught
K > 1 SRM flag always false	Caught
Combined peeking flag always false	Caught
Peeking-only SRM flag always false	Survived — known
K = 20 standard error fixed at 0.5	Survived — new
Incorrect master-seed constant	Caught
Ignoring Python version	Caught
Ignoring NumPy version	Caught
Ignoring SciPy version	Caught
Empirical SE substituted for bias	Caught
Coverage MCSE fixed at zero	Caught
Incorrect clustered SRM label	Caught
Pooled threshold changed to 0.02	Caught
Missing intervals reported as zero	Caught
Run commit substituted for summary commit	Caught
Scenario settings validation removed	Caught for all ten settings
Library-source check removed	Caught
Final deletion error allowed to interrupt reporting	Caught
The new tests genuinely improve protection. The surviving K = 20 mutation is a test gap. I found no corresponding error in the current implementation.
5. Can you produce and correct the summary?
Yes, under the ordinary successful-output case.

I reproduced this workflow using a made-up database and a temporary Git remote.
Step	Result
Generate the first CSV from clean main	Passed
Immediately regenerate with the uncommitted CSV present	Correctly refused
Commit the CSV on a separate branch	Passed
Merge that branch into main and push	Passed
Generate the second CSV from clean main	Passed
Observe updated summary provenance	Passed
The repository's prohibition against committing directly to main does not create an unavoidable deadlock.

The important procedural requirements are:
1. Record the completed database's SHA-256 in the DEVLOG before running the summary.
2. Independently verify that the database still has that hash.
3. Generate the summary from clean, pushed main.
4. Preserve the original CSV through a branch and merge.
5. Apply any necessary summary correction under Amendment 14.
6. Regenerate from the unchanged database and retain both versions.
The summary script computes a hash, but it does not compare it with a previously recorded DEVLOG hash. That remains a manual responsibility.

The failed-output cases in I4 still need clarification.
6. What could force another pilot or main run?
Change or event	Another pilot?	Another main run?
Fix guard before pilot	No	No
Add missing tests	No	No
Clarify Amendment 14	No	No
Change simulation, analysis or storage code after pilot but before main	Yes	Not started
Correct summary-only code	No	No
Discover a bug affecting stored values after starting main	No, on the same machine	Yes
Replace the machine after starting main	Yes	Yes, if the original environment cannot be restored
Ordinary interruption with intact database and unchanged environment	No	Resume
Discover that different simulator code executed	Potentially, depending on when discovered	Yes, if stored values could differ
If the pilot estimate exceeds 24 hours, Amendment 12 still requires a further amendment defining the split before the main run.
7. Recommended order of work
Before the timing pilot
- [ ] Address stale bytecode and imported-code provenance.
- [ ] Verify the effective GitHub remote.
- [ ] Add the K = 20 and peeking SRM regression tests.
- [ ] Add database completeness checks now to avoid changing runner code later.
- [ ] Resolve Amendment 14's recovery and failed-summary cases.
- [ ] Verify the guard and metadata collection on the actual Windows machine.
- [ ] Enable the pilot and update its corresponding test in the same commit.
- [ ] Confirm CI passes on that exact commit.
Before the main run
- [ ] Record the pilot outcome and manually verify deletion of its database and WAL.
- [ ] Resolve the splitting decision, including an amendment if required.
- [ ] Enable the main run and update its corresponding test.
- [ ] Verify the dedicated clone, dependency versions and clean working tree.
- [ ] Push the annotated simulation-main-run-1 tag.
- [ ] Record the environment in the DEVLOG using the separate clone.
8. What I did not check
- Native Windows execution. The Windows encoding failure was simulated.
- Live GitHub Actions results or the future run-enabling commits.
- The entire repository test suite. I ran 146 targeted tests.
- A complete independent reconstruction of the simulator's probability distributions or the previous audit's 18,000-replication replay.
- Real pilot timing, reserved-seed output or study performance.
- Real machine failure, physical database corruption or cross-platform numerical equivalence.
- The external Scope of Work.
- The confirmatory Upworthy split, the frozen count-only analysis or the second study's scenarios.
I also did not independently establish that every historical statement about previously seen results is complete.
Final verdict
Ready after listed fixes.

The statistical and summary-test improvements are convincing. I would settle the two remaining guard weaknesses before authorizing the pilot and the three recovery and reporting issues before authorizing the main study.

My recommendation is to handle all five together before the pilot. That minimizes the chance of needing a second pilot and leaves the registered recovery procedure settled before any study results exist.
~~~~

## Review 2: the same chat as Audit 3

Asked only to review the fixes. Not independent.

~~~~text
Review the fixes.

I'll fetch the repository and see what has changed since audit-3. Your audit rules still apply.

Re-check of the Audit 3 fixes, at 903d248

Ready for the pilot, as long as the commit that turns it on also handles finding 8. Before the main run, also fix new finding A below.

The simulator, z-test, SRM check, peeking check, grid and lockfile are unchanged since audit-3, so my earlier results for them still hold. All 880 tests pass. I followed the same rules as before: no reserved seeds, no pilot or main run, and no rates.

The 13 findings
#	Status	What I checked
1	Fixed	In a fresh clone from GitHub, the guard stopped for another checkout's library, tracked, untracked and hidden edits, another branch, an unpushed commit and no network. It passed for clean main and for an older pushed commit.
2	Fixed	Amendment 14 covers stopped runs, bugs found later, reruns and old results. I found no contradiction with the code.
3	Fixed	The five planted bugs are now caught. The gap in your devlog is real: an SRM flag that is always False only in the peeking block still passes. So does a wrong standard error only at K = 20. Neither blocks.
4	Fixed	A changed seed and changed versions are both caught.
5	Fixed	Scenario settings, run details and missing intervals are all in the file. My separate calculation still matches every value.
6	Fixed	All the planted bugs I listed are caught.
7	Fixed	With a locked file, the pilot warns, prints the time and keeps the real error.
8	Open	test_run_simulation_pilot.py:66 and test_run_simulation_cli.py:141 still require the flags to be False.
9	Fixed	Wrong IDs and changed settings are refused.
10	Open	Nothing has changed, and the devlog doesn't mention it. It doesn't block.
11	Mostly fixed	See new finding C.
12	Fixed	Amendment 14, change 14 defines "analysis code".
13	Fixed in the repository	The Scope of Work still needs its two edits, as your devlog says.

Finding 8: setting PILOT_RUN_ENABLED = True makes line 66 fail, so CI will fail on the commit the pilot runs from. Change that test in the same commit. The main run needs the same at line 141.

New findings

A. Important: the branch and clean-tree checks no longer have a working test

Where: tests/test_run_simulation_cli.py:113; scripts/run_simulation.py:459-468
Why it matters: the guard works today, but a later edit could remove either check unnoticed.
Case: I removed each check in turn, and all 319 related tests still passed. At audit-3, the same two bugs were caught. The test's fake Git answers "deadbeef" to every other command. The new hidden-edit check reads the lowercase "d" as a hidden file and stops, so the test passes for the wrong reason.
What would close it: wrong-branch, edited-file and untracked-file cases in test_run_guard.py, which uses a real repository, each matching its own message.
Status: reproduced. Blocks: main run only. Amendment: no.

B. Minor: the main run doesn't print what Amendment 14 asks you to record

Where: scripts/run_simulation.py:509-524; Amendment 14, change 5
Why it matters: the DEVLOG must note the machine, operating system and versions at every start and resume. Only the pilot prints them, and the results file stores neither the operating system nor the DuckDB version.
Case: a resume prints only progress lines and the final count, so these details are easy to miss.
Status: read only. Blocks: neither. Amendment: no.

C. Minor: the CPU line won't show the model name on Windows

Where: scripts/run_simulation.py:579
Why it matters: Amendment 12, change 2 asks for the CPU model.
Case: Python's Windows code returns a family and model number, such as "Intel64 Family 6 Model 140", not the product name. Note the name by hand along with the memory.
Status: read only. Blocks: neither. Amendment: no.

D. Minor: the summary may refuse your file on another computer

Where: scripts/summarize_simulation.py:166
Why it matters: θ is recomputed and must match exactly, so a last-digit difference in SciPy on another system stops someone from reproducing your summary. It fails safely and doesn't affect your own run.
Case: changing θ by the smallest possible amount in a made-up file gave "settings mismatch".
Status: reproduced with a simulated difference. Blocks: neither. Amendment: no.
What I did not check
CI results: GitHub's Actions page couldn't be read from here, so confirm that 903d248 is green.
Windows: nothing was run on it.
Scope of Work: I haven't seen an updated copy.
Verdict

Ready for the pilot, with the finding 8 test changed in the commit that turns it on.

Before the main run: fix A, and change the matching test at line 141 when you enable it. B is worth doing at the same time. None of these changes touches the code that Amendment 12 says would force a second pilot.
~~~~

## Review 3: Claude Opus 5.6, new chat

Given the re-check prompt.

~~~~text
I'll clone the repo at 903d248, read the earlier audit and the plan, and then test each claim in throwaway copies using off-grid settings only.

Re-check of ExperimentGuard at 903d248

There are no critical findings. You can run the pilot now if you follow the steps under finding 1. The main run needs findings 1 to 4 settled first. The fixes broke nothing I could find:

All 880 tests pass.
The simulator, analysis functions, grid and lockfile are unchanged since 366863c.
12,000 off-grid rows from the old and new code are identical, and all match my own formulas.
Your claims

I planted 62 bugs, one at a time, and the related tests caught 47. Of the 15 that survived, 2 were harmless and 13 were real gaps.

Finding	Result
1	Partly fixed. All four original cases are now refused, but see findings 1, 2 and 7.
2	Partly fixed. Most cases are covered, but see findings 3 and 4.
3	Partly fixed. The five original bugs are caught, but the remaining gap is wider than you listed (finding 5).
4	Fixed.
5	Fixed.
6	Fixed. All the original bugs are caught.
7	Fixed, with a simulated delete error.
8	Works for the main run. The pilot test needs more than a flipped value (finding 9).
9	Fixed.
10	Unchanged, as you said.
11	Partly fixed. Windows won't print the CPU's model name (finding 10).
12	Fixed.
13	The parts in the repo are fixed. I can't see the Scope of Work.
Critical

None.

Important
1. "On GitHub's main" really means "on whatever origin points to"
Where: run_simulation.py:475-485
Why it matters: Amendment 14, change 4 tells you to make a separate clone for the run. If you clone from a folder on your computer, origin is that folder.
Case: I committed a change to stop at p < 0.10 in a local clone and never pushed it. I then cloned that folder, and the guard accepted the commit, which does not exist on GitHub.
Status: reproduced.
Blocks: the main run. For the pilot, a check by hand is enough: clone from the GitHub URL and confirm it with git remote -v.
Amendment: no.
2. The guard does not compare installed packages with uv.lock
Where: run_simulation.py:455-487
Why it matters: Amendment 14, change 1 counts locked versions as something that can alter results. If you notice a wrong version afterwards, you would need a full rerun.
Case: the guard accepted NumPy 2.6.0 and SciPy 1.17.1 (the lock has 2.5.5 and 1.18.1). It also accepted a SciPy I had edited to halve every p-value.
Status: reproduced. uv run restored the locked NumPy version, but calling the environment's Python directly, or using --no-sync, did not.
Blocks: the main run, unless you start it from a fresh environment with uv run --locked. Do the same for the pilot.
Amendment: no.
3. Changes 9 and 10 contradict each other for an abandoned run
Where: ademp.md:1385-1397; summarize_simulation.py:160-163
Why it matters: change 9 says every earlier run is reported for each scenario it completed. Change 10 says nothing is read until all 270 scenarios are stored, which never happens in an abandoned file. It doesn't say whether the later complete run satisfies this.
Case: a made-up file with 200 scenarios is refused by the summary script, so the report that change 9 requires can't be produced today. Your DEVLOG defers the code, which is fine, but the rule itself needs settling.
Status: contradiction read, refusal reproduced.
Blocks: the main run.
Amendment: yes, one sentence.
4. There is no rule for a crash whose fix can't change stored values
Where: ademp.md:1347-1364; run_simulation.py:233
Why it matters: change 2 requires a rerun only for bugs that could change a stored value. Change 4 allows a resume only from the same commit. A crash in the progress message, for example, fits neither rule.
Case: resuming with a new commit name is refused. The plan doesn't say whether to abandon the file and rerun.
Status: refusal reproduced, gap read.
Blocks: the main run, because this rule is only worth having if it is written first.
Amendment: yes. The simplest rule is that any change to the run commit means a full rerun.
5. The SRM test gap covers more than the peeking block
Where: tests/test_run_grid_combined.py:93-100; tests/test_run_grid.py
Why it matters: the SRM block exists to measure this flag. Under change 2, a bug found later would force a rerun.
Case: a flag that is always False in the core, SRM and peeking blocks together (162 scenarios) passes every related test. A wrong p-value, upper limit or peeking flag at K = 20 also passes, because the new test only uses K = 5.
Status: reproduced. The code is correct today: the flag and every analysis column matched my recomputation at off-grid settings, including K = 6, 8 and 12.
Blocks: neither.
Amendment: no.
Minor

None of these blocks either run.

#	Finding	Where	Case	Status	Amendment
6	Two guard checks have no test	tests/test_run_guard.py	Ignoring a failed fetch, or ignoring untracked files, passes every test. The real code handles both.	Reproduced	No
7	Rarer ways past the guard	run_simulation.py:461-473	It accepted a stray scripts/yaml.py hidden by status.showUntrackedFiles=no or .git/info/exclude. It also accepted stale compiled code, and Git environment variables pointing to another clone.	Reproduced	No
8	Some resume details are not stored or checked	run_simulation.py:208-236	A resume with another DuckDB version and operating system was accepted. The main run doesn't print what change 5 wants in the DEVLOG, and nothing checks for the run tag in change 6.	Resume reproduced, rest read	No
9	Flipping the pilot test's assertion is not enough	tests/test_run_simulation_pilot.py:65-68	The second half still expects a refusal, so CI would fail. No real pilot can start from it.	Reproduced	No
10	The pilot's printed record is incomplete	run_simulation.py:573-585	On Windows, Python returns a family and model number, not the CPU name that Amendment 12 asks for. Write the name down with the memory. Removing the commit, cores, DuckDB or estimate line passes every test.	CPU read, rest reproduced	No
11	The wording on the main seed is wrong	ademp.md:1399-1403	Change 11 calls itself the only use of the seed outside the main run, but the count-only block already used it. Regenerating one replication also means redrawing all earlier ones in that scenario.	Read	Yes, wording
12	Package changes between pilot and main run are not covered	ademp.md:1238-1241	A new DuckDB or NumPy version could change the timing, but it isn't listed as a reason to repeat the pilot.	Read	Yes, one phrase
Could the guard wrongly stop you?

I found no case where it would block a valid run for good:

Older commit: a run commit that is behind GitHub's main is accepted.
Windows line endings: a clone with Windows line endings is clean and gives the same grid.
Hard kills: after 52 hard kills, 40 of them during rapid made-up writes, Git still saw a clean folder and the file reopened.

Two things will stop it temporarily:

GitHub is unreachable: this also stops a resume, so retry later.
A log file inside the clone: redirecting output to something like main.log makes the folder unclean. Save logs elsewhere.
Can the summary be produced and corrected?

Yes. I ran the whole cycle on made-up rows for all 270 scenarios: create, commit, merge a fix, regenerate. It never got stuck, but expect the following:

Commit between runs: each new version must be committed before the next one. A write that fails halfway must be restored first.
Every row changes: each row holds the summary commit, so a file comparison won't show which values moved.
Commit from the run clone: if you commit performance.csv from another clone, git pull in the run clone stops until you remove its copy.
Leftover .wal file: the summary refuses to run. Resuming from the run commit clears it, so record the SHA-256 after that.

The file's hash stayed the same through repeat runs, refused resumes and reads.

What could force a second pilot or a rerun?
Second pilot: unlikely. Off-grid timing suggests well under 24 hours (about 0.7 hours on my machine), so you shouldn't need to split the run. Splitting would need new runner code. Changing the guard after the pilot doesn't require another one under Amendments 12 and 14.
Rerun: findings 1 and 2 are the realistic causes. The stored rows hold everything the plan's measures need.
What I did not check
Anything on Windows itself, including real file locking.
GitHub's CI results, which I couldn't open. I ran the suite on Python 3.12 only.
Real draws from the reserved seeds, or any rates for scenarios 1–270.
Whether resumed runs match uninterrupted ones. The earlier audit did this, and that code is unchanged.
The simulator against the plan from scratch.
ademp2.md, the Upworthy reports, the confirmatory plan and the Scope of Work.

Your rules: I kept to them, and a tripwire that raises on any reserved seed never fired. I flipped the run flags only in scratch copies with no link to GitHub.

One mistake of mine: my edited SciPy briefly leaked into my main test environment. I rebuilt it, verified the files and repeated the affected tests. I did not repeat the kill, hash and summary checks, which don't depend on p-values.

Verdict

Ready after listed fixes.

Pilot: ready now, using a fresh clone from the GitHub URL and uv run --locked. The commit that enables it must also fix the test in finding 9.
Main run: first write a short Amendment 15 covering findings 3 and 4, and add 11 and 12 while you're there. Then fix findings 1 and 2 in the guard, or check both by hand and record it in the DEVLOG.
Best order: do all of this, plus the tests in finding 5, before the pilot, so that only the run flags and their tests change afterwards.
~~~~
