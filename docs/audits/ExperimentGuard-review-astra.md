> GPT-6.3 Astra's review of `audit-2-fixed-3`, received on 2026-12-27. The words are
> unchanged; headings, tables, bold and one code span were restored from pasted
> text.

# Pre-freeze audit — audit-2-fixed-3

**Verdict:** I would make one more round of fixes before freezing.

I found no numerical errors in the statistical calculations I tested. I did reproduce four weaknesses in the run safeguards that could break Amendment 5, including one that produced an incorrect result.

Reviewed commit [c5dabb6](https://github.com/JosueFC/experiment-guard/commit/c5dabb628123322ff3c3b9bc1c3c68d31640117a). I formed my independent assessment before reading the earlier audits.

All experiments used synthetic data. I did not download or open Upworthy data, invoke --frozen-run, or create or push any Git tag.

## Findings

### 1. The verified file can differ from the analyzed file

**Severity:** High — wrong number

[scripts/run_set_level.py:488–493](https://github.com/JosueFC/experiment-guard/blob/c5dabb628123322ff3c3b9bc1c3c68d31640117a/scripts/run_set_level.py#L488) · [transform/models/staging/_sources.yml:14–15](https://github.com/JosueFC/experiment-guard/blob/c5dabb628123322ff3c3b9bc1c3c68d31640117a/transform/models/staging/_sources.yml#L14)

The runner verifies the CSV's SHA-256, then dbt independently opens that pathname. A replacement between those operations goes undetected.

**Case I ran:** I generated 20 synthetic two-arm experiments, verified their file using its synthetic SHA-256, replaced one experiment's counts, and executed the actual dbt build, record loading, count validation, set formation and per-set calculations.

| Result | Original | Replaced |
|---|---|---|
| First experiment | (10, 10) | (20, 0) |
| Experiments | 20 | 20 |
| Arms | 40 | 40 |
| dbt build | Passed | Passed |
| Runner count check | Passed | Passed |
| ΣXᵢ | 0 | 20 |
| φ | 0.0000 | 1.0000 |

The report would retain the original hash despite analyzing different contents.

**Fix:** Copy the source into the temporary directory, verify that copy, and configure dbt to read exclusively from it.

### 2. Two simultaneous attempts can both claim the run

**Severity:** High — potential repeated analysis

[scripts/run_set_level.py:442–463](https://github.com/JosueFC/experiment-guard/blob/c5dabb628123322ff3c3b9bc1c3c68d31640117a/scripts/run_set_level.py#L442)

The recovery logic assumes an identical annotated tag object uniquely identifies the current attempt. Two checkouts using the same commit, Git identity, message and timestamp within the same second can generate identical objects.

**Case I ran:**

- Calculated two annotated-tag object IDs using identical metadata, without creating either tag. Both produced 9b1c944ae9d8ebdbebaadf010e0b3e766233ef38.
- Verified in temporary repositories that pushing an already-identical branch reference returns success with [up to date].
- Simulated a failed second push against the actual claim_run() function, with the remote returning the identical object ID.

**Actual result:** The second claim_run() returned successfully, allowing calculation to proceed.

The tag-specific operations were mocked to respect your restrictions. The object identity and Git reference behavior were tested directly.

**Fix:** Include a unique attempt identifier in every annotated tag message. Retain the existing remote-object verification for lost push replies.

### 3. The runner can verify one remote and push to another

**Severity:** High — violation of Amendment 5, change 1

[scripts/run_set_level.py:346, 436, 459](https://github.com/JosueFC/experiment-guard/blob/c5dabb628123322ff3c3b9bc1c3c68d31640117a/scripts/run_set_level.py#L346)

Git permits origin to have different fetch and push URLs. The runner verifies the fetch destination and assumes a successful push updated that same destination.

**Case I ran:** I created two temporary Git repositories, configured one as the fetch destination and the other as the push destination, and exercised the runner's checks using simulated tag responses and a real temporary branch push.

| Check | Result |
|---|---|
| check_tags() | Passed |
| claim_run() | Returned successfully |
| Reference at verified destination | Absent |
| Reference at push destination | Present |

A subsequent checkout could still believe the run was available.

**Fix:** Verify the repository identity and all effective push URLs before opening data. Confirm the exact run object at the intended GitHub repository after a successful push as well.

### 4. The history check misses previously committed reports

**Severity:** Medium — violation of Amendment 5, change 1.1

[scripts/run_set_level.py:321–330](https://github.com/JosueFC/experiment-guard/blob/c5dabb628123322ff3c3b9bc1c3c68d31640117a/scripts/run_set_level.py#L321)

The command `git log --all --oneline -- <path>` does not establish that a report has never existed in any branch's history.

**Cases I ran:**

| Synthetic repository history | Expected | Actual |
|---|---|---|
| Report committed on an unfetched remote branch | Stop | Passed |
| Report committed on a branch subsequently merged while retaining the other parent's tree | Stop | Passed |

In the second case, git log --all --full-history successfully found the report commit.

The earlier audit identified this weakness. I independently reproduced it. The remote run tag provides another safeguard, but Amendment 5 explicitly requires both checks.

**Fix:** Fetch all relevant remote branches, reject incomplete history, and use --full-history for both output paths.

## Statistical verification

I found no reportable numerical defect in the following checks.

| Component | Result |
|---|---|
| SRM and pooled dispersion calculations | Passed |
| Imbalance decision at 15 versus 16 experiments | Passed |
| Eligibility filtering and incomplete sets | Passed |
| Earliest timestamp and any-arm window membership | Passed |
| Segment φ using summed statistics and degrees of freedom | Passed |
| Clopper–Pearson interval boundary cases | Passed |
| Independent reconstruction of both bootstrap intervals | Passed |
| Segment sizes of 0, 1, 19, 20, 21, 51 and 52 sets | Passed |
| Synthetic dbt builds | Passed |

The numerical checks used the project's pinned NumPy, SciPy, DuckDB, dbt-core and dbt-duckdb versions, with a separate synthetic bootstrap seed.

## can wait

- Negative impressions — _staging.yml:25–28 and srm.py:58–59. I reproduced a successful dbt build followed by a ValueError with counts (-1, 21). Address before the confirmatory run. The exploratory file's documented prior checks reduce this risk.
- Hidden working-tree edits — run_set_level.py:370. I reproduced a modified tracked file passing the clean-tree check with Git's assume-unchanged flag. Use a fresh checkout for the eventual run.

**Bottom line:** I would preserve the statistical implementation unchanged and concentrate the remaining work on the four run safeguards. Finding 1 is the strongest reason to delay the freeze because it demonstrably changes a reported statistic while passing the existing validation steps.
