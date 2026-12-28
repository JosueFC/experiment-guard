> The Audit 2 auditor's last two replies, both received on 2026-12-27. The words are
> unchanged; headings, tables and code formatting were restored from pasted text.

# Check of `audit-2-fixed-2`

I'll confirm the tag first, then read the diff before running anything. The limits are the same: synthetic data, a local remote, made-up tag names, and no --frozen-run.

**Not ready to freeze yet.** One thing must be fixed first; everything else passes. I reviewed 107f47d, which is both audit-2-fixed-2 and main.

## Fix first

**The run is still lost if the push reply drops while GitHub is still processing the tag.** scripts/run_set_level.py:430-440

- Cause: the first check happens immediately. If origin answers but doesn't show the tag yet, line 440 returns "not pushed" straight away. The 5, 15 and 30 second waits are only used when origin can't be reached.
- Case: I dropped the connection while the server was still working:
  - At 1.0 s the push failed. The check in the same second saw no tag, so the script deleted the local tag and stopped.
  - When I looked 5 seconds later, the tag was on origin.
  - The retry stopped with "the run is done", with nothing computed.
- Why it matters: a reply is often lost for exactly this reason, because the server hasn't finished yet. My earlier advice didn't mention this timing.
- What would close it: treat "not shown" as final only after the last check. A different tag object can still stop the run at once. Add a test where the tag appears on the second check.

## Your three questions

**1. Failing cases**

| Case | Result |
|---|---|
| Push accepted, reply lost | Fixed: the run continues and saves both files |
| Same, with origin unreachable for the first two checks | Fixed: the run continues |
| Push arrived, origin unreachable for all four checks (about 50 s) | Stops safely with "did not confirm"; the retry is refused |
| Push never arrived, origin unreachable | Stops safely; the retry works |
| Either output file unwritable, or a full disk | Fixed: stops before the tag, leaves nothing behind, and a retry works once the file is writable |

The third case doesn't block the freeze. No script can rule it out completely, nothing is computed, and Amendment 5, change 1.4 covers it.

**2. Report wording:** nothing in the changed sentences is stronger than the evidence.

**3. Anything broken, or a new way to lose the run:** I found neither; the problem above is what remains of the original one. All 485 tests pass, and they caught all 11 breaks I made to the new code and the window start.

I couldn't test a real GitHub push or Windows itself. I kept the same limits as before.

Once that check is fixed, I only need to see that one change to confirm "ready to freeze".

# Check of `audit-2-fixed-3`

I'll look for the tag again first, since it wasn't on GitHub when I last checked.

**Ready to freeze**

This applies to `c5dabb628123322ff3c3b9bc1c3c68d31640117a`, which is both `audit-2-fixed-3` and `main`. Any later change to `src/`, `scripts/`, `transform/`, `tests/` or the locked dependencies needs a new check.

**The failing case is fixed.** I dropped the connection while the server was still working. The first check, at 1.1 s, didn't show the tag. The second, at 6.1 s, did, and the run continued and saved both files.

**The diff is as you described.** The only code change is in `push_reached_origin` (`scripts/run_set_level.py:430-444`), with its tests in `tests/test_run_safety.py`. The rest is `DEVLOG.md` and `docs/ademp.md`.

**Nothing else changed for the worse:**

- Other push cases: a lost reply still continues, including when origin is unreachable for the first two checks. A refused push stops, and a retry works.
- Tests: all 488 pass and lint is clean. They caught all five breaks I made to the new check, including going back to the old behaviour.
- Limits: kept as before. Neither real run tag exists on GitHub.

**Two things to know for the run:**

- Don't press Ctrl+C if it seems stuck at the push. After a failed push, the script checks for about 50 seconds and prints nothing. Interrupting it leaves the local run tag behind, which blocks a retry.
- One rare case remains. If the push arrives but GitHub can't be reached for all four checks, the run stops with nothing computed and a retry is refused. Amendment 5, change 1.4 covers this.

I also read Amendment 6. The accidental download changes nothing in the code or the rules for this run. I can't verify from the repo that neither split was opened, so that rests on your record.
