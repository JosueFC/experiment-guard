"""Run the set-level checks on Upworthy once (docs/ademp.md, Amendments 2 to 5).

Run from the repo root: uv run python -m scripts.run_set_level --frozen-run
"""

import argparse
import csv
import math
import os
import platform
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Sequence
from pathlib import Path

import duckdb
import numpy as np
import scipy
from scripts.download_upworthy import DEST, SHA256, sha256_of

import experimentguard
from experimentguard.segmentsummary import (
    MIN_SETS_FOR_FULL_PHI_CI,
    MIN_SETS_FOR_PHI_CI,
    N_RESAMPLES,
    RUN_LENGTH,
    CheckSummary,
    SegmentSummary,
    summarise_segment,
)
from experimentguard.setformation import (
    SET_SIZE,
    ExperimentRecord,
    SetFormation,
    form_sets,
)
from experimentguard.setlevel import (
    CLAIM_MESSAGE,
    imbalance_count_check,
    pooled_dispersion_check,
)

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = DEST
REPORT_PATH = ROOT / "docs" / "upworthy_set_level.md"
SETS_PATH = ROOT / "data" / "derived" / "upworthy_set_level_sets.csv"

# The run is allowed only from this tag, which is created after Audit 2.
FROZEN_TAG = "setlevel-frozen-2"

# Pushed just before the first statistic. Once it exists, the run is done.
RUN_TAG = "setlevel-run-exploratory"

# Seconds to wait before each check of whether a failed push reached GitHub.
PUSH_CHECK_WAITS = (0, 5, 15, 30)

# Bytes written to test each output file; far more than either one needs.
OUTPUT_ROOM = 1_000_000

# Fixed by Amendment 4, change 4. Never use this seed in a test.
MASTER_SEED = 20261226

SEGMENTS = ("before", "inside", "after")

# One row per complete set, with the columns listed in Amendment 5, change 3.
SET_COLUMNS = (
    "segment",
    "position",
    "first_created_at",
    "last_created_at",
    "sum_x",
    "sum_df",
    "phi",
    "pooled_p_value",
    "pooled_flagged",
    "n_p_below_half",
    "count_flagged",
)

# Exploratory split, from the Day 13 devlog entry: tests, arms, flagged tests.
EXPECTED_COUNTS = (4_873, 22_666, 1_050)

# One row per test, with columns in ExperimentRecord order. form_sets does the
# ordering that matters; this ORDER BY only makes the rows reproducible.
QUERY = """
SELECT
    t.test_id,
    t.first_created_at,
    t.in_flagged_window,
    list(a.impressions ORDER BY a.package_id) AS arm_counts
FROM fct_tests AS t
JOIN fct_arms AS a
    ON t.test_id = a.test_id
GROUP BY
    t.test_id,
    t.first_created_at,
    t.in_flagged_window
ORDER BY t.test_id
"""


def load_records(con: duckdb.DuckDBPyConnection) -> list[ExperimentRecord]:
    """Read one ExperimentRecord per test from the dbt marts."""
    return [
        ExperimentRecord(
            test_id=test_id,
            first_created_at=first_created_at,
            in_flagged_window=bool(in_flagged_window),
            arm_counts=tuple(arm_counts),
        )
        for test_id, first_created_at, in_flagged_window, arm_counts in con.execute(
            QUERY
        ).fetchall()
    ]


def check_counts(records: Sequence[ExperimentRecord]) -> None:
    """Stop unless the data has the known numbers of tests, arms and flags."""
    counts = (
        len(records),
        sum(len(r.arm_counts) for r in records),
        sum(r.in_flagged_window for r in records),
    )
    if counts != EXPECTED_COUNTS:
        raise SystemExit(
            f"Expected (tests, arms, flagged tests) {EXPECTED_COUNTS}, got {counts}"
        )


def summarise_all(
    formation: SetFormation, *, master_seed: int
) -> dict[str, SegmentSummary]:
    """Summarise each segment with its own two generators (Amendment 4)."""
    children = np.random.SeedSequence(master_seed).spawn(2 * len(SEGMENTS))
    rngs = [np.random.Generator(np.random.PCG64(child)) for child in children]
    return {
        name: summarise_segment(
            getattr(formation, name), rng=rngs[i], run_rng=rngs[i + len(SEGMENTS)]
        )
        for i, name in enumerate(SEGMENTS)
    }


def set_rows(formation: SetFormation) -> list[dict[str, object]]:
    """Return one row per complete set, with the keys in SET_COLUMNS.

    Positions start at 1 in each segment. Segments follow the order in SEGMENTS.
    """
    rows: list[dict[str, object]] = []
    for name in SEGMENTS:
        segment = getattr(formation, name)
        for position, test_set in enumerate(segment.sets, start=1):
            counts = [record.arm_counts for record in test_set]
            pooled = pooled_dispersion_check(counts)
            count = imbalance_count_check(counts)
            rows.append(
                {
                    "segment": name,
                    "position": position,
                    "first_created_at": test_set[0].first_created_at,
                    "last_created_at": test_set[-1].first_created_at,
                    "sum_x": pooled.statistic,
                    "sum_df": pooled.df,
                    "phi": pooled.phi,
                    "pooled_p_value": pooled.p_value,
                    "pooled_flagged": pooled.flagged,
                    "n_p_below_half": count.n_imbalanced,
                    "count_flagged": count.flagged,
                }
            )
    return rows


def save_set_rows(rows: Sequence[dict[str, object]]) -> None:
    """Write the rows to SETS_PATH as CSV, creating its folder if needed."""
    SETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SETS_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SET_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _interval(ci: tuple[float, float]) -> str:
    if math.isnan(ci[0]):
        return "not estimable"
    return f"{ci[0]:.4f} to {ci[1]:.4f}"


def _share(result: CheckSummary, n_sets: int) -> str:
    if n_sets == 0:
        return "not estimable"
    return f"{result.n_flagged}/{n_sets} = {result.share:.4f} ({_interval(result.ci)})"


def _approximate(summary: SegmentSummary) -> str:
    if math.isnan(summary.phi_ci[0]):
        return "not applicable"
    return "yes" if summary.phi_ci_approximate else "no"


def format_report(
    summaries: dict[str, SegmentSummary],
    *,
    n_missing_timestamp: int,
    metadata: dict[str, object],
) -> str:
    """Return the Markdown report for the three segments."""
    lines = [
        "# Set-level checks on the Upworthy exploratory split",
        "",
        "Amendment 2, change 6 of docs/ademp.md, with Amendments 3 to 5. Generated",
        "by `scripts/run_set_level.py`; do not edit by hand.",
        "",
        "## Set formation",
        "",
        f"Tests with no creation timestamp: {n_missing_timestamp:,}",
        "",
        f"| Segment | Complete sets of {SET_SIZE} | Tests in dropped final set "
        "| Tests excluded |",
        "|---|---|---|---|",
    ]
    for name, s in summaries.items():
        lines.append(f"| {name} | {s.n_sets:,} | {s.n_dropped} | {s.n_excluded:,} |")

    lines += [
        "",
        "A test is excluded if any arm's expected count is below 5. A test with one",
        "arm would have stopped the run, because it fails a dbt test.",
        "",
        "## Share of sets flagged",
        "",
        "Flagged sets / complete sets, with the Clopper-Pearson 95% interval. Under",
        "random equal assignment, pooled dispersion still flags about 1% of sets and",
        "the imbalance count about 0.59%, by chance.",
        "",
        "| Segment | Pooled dispersion (primary) | Imbalance count (secondary) |",
        "|---|---|---|",
    ]
    for name, s in summaries.items():
        pooled, count = _share(s.pooled, s.n_sets), _share(s.count, s.n_sets)
        lines.append(f"| {name} | {pooled} | {count} |")

    lines += [
        "",
        "These intervals assume that sets are independent. If bad sets cluster in",
        "time, they are too narrow: in simulations where a fifth of sets were bad, in",
        "runs of about 4, they contained the true share 62% to 67% of the time, not",
        "95%. Longer runs are worse.",
        "",
        "## Dispersion φ over complete sets",
        "",
        "φ is close to 1 under random equal assignment. It is an estimate, not a",
        f"test. The 95% intervals come from {N_RESAMPLES:,} resamples of single sets,",
        f"and of runs of {RUN_LENGTH} consecutive sets as a sensitivity analysis.",
        "",
        "| Segment | φ | Single sets | Runs of sets | Approximate "
        f"({MIN_SETS_FOR_PHI_CI} to {MIN_SETS_FOR_FULL_PHI_CI - 1} sets) |",
        "|---|---|---|---|---|",
    ]
    for name, s in summaries.items():
        phi = "not estimable" if math.isnan(s.phi) else f"{s.phi:.4f}"
        lines.append(
            f"| {name} | {phi} | {_interval(s.phi_ci)} | {_interval(s.phi_run_ci)} "
            f"| {_approximate(s)} |"
        )
    lines += [
        "",
        f"Intervals need at least {MIN_SETS_FOR_PHI_CI} complete sets. The interval",
        "from runs of sets was somewhat too narrow at every size checked: for",
        "independent sets, it contained the true φ 87% of the time with 20 sets, 92%",
        "with 52 and 93% with 95. Both intervals are",
        "too narrow if bad sets cluster in time. Their widths are not evidence for or",
        "against clustering.",
        "",
        "## Reading the results",
        "",
        "- The segment inside the window is a positive control, not evidence: the",
        "  window was found by looking for imbalance.",
        "- The segments before and after the window are not a fresh test. An earlier",
        "  check of each test on its own had already flagged 18 of 3,823 tests there",
        "  at p < 0.001, against about 4 expected by chance.",
        f"- Results for each set are in `{SETS_PATH.name}`. No analysis",
        "  of them was planned, so any pattern found there is exploratory.",
    ]
    if any(s.pooled.n_flagged or s.count.n_flagged for s in summaries.values()):
        lines += [
            "",
            "Sets can be flagged by chance, so a flag on a single set can be a false",
            "alarm. Compare the shares above with the nominal rates. When a set is",
            "flagged, the checks report only this:",
            "",
            f"> {CLAIM_MESSAGE}",
        ]

    lines += ["", "## Run details", ""]
    lines += [f"- {key}: {value}" for key, value in metadata.items()]
    return "\n".join(lines) + "\n"


def _git(*args: str) -> str:
    """Run git in this checkout and return its output."""
    done = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def check_library_source() -> None:
    """Stop unless experimentguard was imported from this checkout's src folder."""
    origin = experimentguard.__file__
    src_dir = (ROOT / "src").resolve()
    if origin is None or not Path(origin).resolve().is_relative_to(src_dir):
        raise SystemExit(
            f"experimentguard was imported from {origin!r} (another checkout); "
            f"expected under {src_dir}"
        )


def check_no_earlier_report() -> None:
    """Stop if either output exists now, or was ever committed on any branch."""
    for path in (REPORT_PATH, SETS_PATH):
        if path.exists():
            raise SystemExit(f"{path.name} already exists; the run is done")
        rel_path = path.relative_to(ROOT).as_posix()
        if _git("log", "--all", "--full-history", "--oneline", "--", rel_path):
            raise SystemExit(
                f"{path.name} already exists in git history; the run is done"
            )


def check_tags() -> str:
    """Return the current commit, or stop unless GitHub's tags allow the run.

    The frozen tag must be annotated and mark the current commit on origin, and
    the run tag must not exist, locally or on origin.
    """
    if _git("tag", "--list", RUN_TAG):
        raise SystemExit(f"{RUN_TAG} already exists locally; the run is done")

    frozen_ref = f"refs/tags/{FROZEN_TAG}"
    peeled_ref = f"{frozen_ref}^{{}}"
    run_ref = f"refs/tags/{RUN_TAG}"
    try:
        output = _git("ls-remote", "origin", frozen_ref, peeled_ref, run_ref)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(
            "origin cannot be reached to verify tags; check your network and remote"
        ) from exc

    refs: dict[str, str] = {}
    for line in output.splitlines():
        oid, ref = line.split(maxsplit=1)
        refs[ref] = oid

    if run_ref in refs:
        raise SystemExit(f"{RUN_TAG} already exists on origin; the run is done")
    if peeled_ref not in refs:
        raise SystemExit(f"{FROZEN_TAG} is not an annotated tag on GitHub")

    head = _git("rev-parse", "HEAD")
    if refs[peeled_ref] != head:
        raise SystemExit(f"{FROZEN_TAG} does not mark the current commit ({head[:12]})")
    return head


def check_clean_tree() -> None:
    """Stop if there are uncommitted changes or untracked files."""
    if _git("status", "--porcelain"):
        raise SystemExit("The frozen run needs a clean tree; commit or stash first")


def check_raw_file() -> None:
    """Stop unless the raw file has the published SHA-256."""
    if not RAW_PATH.exists():
        raise SystemExit(f"{RAW_PATH.name} is missing; run download_upworthy.py")
    if sha256_of(RAW_PATH) != SHA256:
        raise SystemExit(f"{RAW_PATH.name} does not match the published SHA-256")


def rebuild_marts(db_path: Path) -> None:
    """Build the dbt models into a new file, or stop if any dbt test fails."""
    if db_path.exists():
        raise SystemExit(f"rebuild_marts needs a new file, got {db_path}")

    # DBT_ variables could point dbt at another project, so none are passed on.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("DBT_")}
    env["EXPERIMENTGUARD_DB"] = str(db_path.absolute())
    done = subprocess.run(
        # This environment's dbt, never another one found on PATH.
        [sys.executable, "-m", "dbt.cli.main", "build", "--profiles-dir", "."],
        cwd=ROOT / "transform",
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode != 0:
        raise SystemExit(
            f"dbt build failed (exit {done.returncode}):\n{done.stdout}{done.stderr}"
        )


def check_outputs_writable() -> None:
    """Stop unless both output files can be written, leaving neither behind."""
    for path in (REPORT_PATH, SETS_PATH):
        created = False
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with path.open("xb") as f:
                    created = True
                    f.write(bytes(OUTPUT_ROOM))
            finally:
                if created:
                    path.unlink(missing_ok=True)
        except OSError as exc:
            raise SystemExit(f"{path.name} cannot be written: {exc}") from exc


def push_reached_origin(tag_object: str) -> bool | None:
    """Return whether origin holds this exact run tag, or None if unknown.

    A push can reach GitHub although its reply is lost, so a failed push proves
    nothing. A tag with the same name but another object is someone else's run.
    """
    run_ref = f"refs/tags/{RUN_TAG}"
    answered = False
    for wait in PUSH_CHECK_WAITS:
        time.sleep(wait)
        # Reset before each check so a later outage overrides an earlier answer.
        answered = False
        try:
            output = _git("ls-remote", "origin", run_ref)
        except subprocess.CalledProcessError:
            continue
        answered = True
        for line in output.splitlines():
            oid, ref = line.split(maxsplit=1)
            if ref == run_ref:
                return oid == tag_object
    return False if answered else None


def claim_run(commit: str) -> None:
    """Push the run tag for this commit, or delete it again and stop."""
    _git(
        "tag",
        "-a",
        RUN_TAG,
        commit,
        "-m",
        f"Exploratory set-level run on {FROZEN_TAG}, attempt {uuid.uuid4()}",
    )
    tag_object = _git("rev-parse", f"refs/tags/{RUN_TAG}")
    try:
        _git("push", "origin", f"refs/tags/{RUN_TAG}")
    except subprocess.CalledProcessError as exc:
        reached = push_reached_origin(tag_object)
        if reached is True:
            return
        reason = (
            f"{RUN_TAG} was not pushed to origin"
            if reached is False
            else f"origin did not confirm {RUN_TAG}"
        )
        try:
            _git("tag", "-d", RUN_TAG)
        except subprocess.CalledProcessError as del_exc:
            raise SystemExit(
                f"{reason}, and deleting the local tag "
                f"also failed; remove it with `git tag -d {RUN_TAG}`"
            ) from del_exc
        raise SystemExit(f"{reason}; local tag deleted") from exc


def frozen_run() -> None:
    """Form the sets, run both checks once and save the report."""
    # Stage 1: checks that open no data.
    check_library_source()
    check_no_earlier_report()
    check_clean_tree()
    commit = check_tags()

    # Stage 2: steps that read data but compute no statistic.
    check_raw_file()
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "experimentguard.duckdb"
        rebuild_marts(db_path)
        # Again, in case the file changed while dbt was reading it.
        check_raw_file()
        with duckdb.connect(str(db_path), read_only=True) as con:
            records = load_records(con)
    check_counts(records)
    formation = form_sets(records)
    check_outputs_writable()

    # Stage 3: push the run tag, then compute the first statistic.
    claim_run(commit)
    save_set_rows(set_rows(formation))
    summaries = summarise_all(formation, master_seed=MASTER_SEED)
    report = format_report(
        summaries,
        n_missing_timestamp=formation.n_missing_timestamp,
        metadata={
            "Git commit": commit,
            "Git tag": FROZEN_TAG,
            "Raw file SHA-256": SHA256,
            "Master seed": MASTER_SEED,
            "Python": platform.python_version(),
            "NumPy": np.__version__,
            "SciPy": scipy.__version__,
            "DuckDB": duckdb.__version__,
            "Tests read": f"{len(records):,}",
        },
    )
    with REPORT_PATH.open("w", encoding="utf-8", newline="\n") as f:
        f.write(report)
    # Not the report itself: φ cannot be printed on every Windows console.
    print(f"Saved {REPORT_PATH.name} and {SETS_PATH.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--frozen-run",
        action="store_true",
        required=True,
        help=f"run once on the exploratory split, from the {FROZEN_TAG} tag",
    )
    parser.parse_args()
    frozen_run()


if __name__ == "__main__":
    main()
