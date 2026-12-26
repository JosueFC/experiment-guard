"""Run the set-level checks on Upworthy once (docs/ademp.md, Amendments 2 to 4)."""

import argparse
import math
import platform
import subprocess
from collections.abc import Sequence
from pathlib import Path

import duckdb
import numpy as np
import scipy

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
from experimentguard.setlevel import CLAIM_MESSAGE

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "transform" / "experimentguard.duckdb"
REPORT_PATH = ROOT / "docs" / "upworthy_set_level.md"

# The run is allowed only from this tag, which is created after Audit 2.
FROZEN_TAG = "setlevel-frozen-2"

# Fixed by Amendment 4, change 4. Never use this seed in a test.
MASTER_SEED = 20261226

SEGMENTS = ("before", "inside", "after")

# Exploratory split, from the Day 13 devlog entry: tests, arms, flagged tests.
EXPECTED_COUNTS = (4_873, 22_666, 1_050)

# TODO (Josue): one row per test, with these four columns in this order:
#   test_id, first_created_at, in_flagged_window, arm_counts
# arm_counts is a list with the impressions of every arm, ordered by package_id.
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


def _interval(ci: tuple[float, float]) -> str:
    if math.isnan(ci[0]):
        return "not estimable"
    return f"{ci[0]:.4f} to {ci[1]:.4f}"


def _share(result: CheckSummary, n_sets: int) -> str:
    if n_sets == 0:
        return "not estimable"
    return f"{result.n_flagged}/{n_sets} = {result.share:.4f} ({_interval(result.ci)})"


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
        "Amendment 2, change 6 of docs/ademp.md, with Amendments 3 and 4. Generated",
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
        "## Share of sets flagged",
        "",
        "Flagged sets / complete sets, with the exact Clopper-Pearson 95% interval.",
        "",
        "| Segment | Pooled dispersion (primary) | Imbalance count (secondary) |",
        "|---|---|---|",
    ]
    for name, s in summaries.items():
        pooled, count = _share(s.pooled, s.n_sets), _share(s.count, s.n_sets)
        lines.append(f"| {name} | {pooled} | {count} |")

    lines += [
        "",
        "## Dispersion φ over complete sets",
        "",
        f"95% intervals from {N_RESAMPLES:,} resamples of single sets, and of runs of",
        f"{RUN_LENGTH} consecutive sets as a sensitivity analysis for clustering in",
        "time. φ is an estimate, not a test.",
        "",
        "| Segment | φ | Single sets | Runs of sets | Approximate |",
        "|---|---|---|---|---|",
    ]
    for name, s in summaries.items():
        phi = "not estimable" if math.isnan(s.phi) else f"{s.phi:.4f}"
        approximate = "yes" if s.phi_ci_approximate else "no"
        lines.append(
            f"| {name} | {phi} | {_interval(s.phi_ci)} | {_interval(s.phi_run_ci)} "
            f"| {approximate} |"
        )
    lines += [
        "",
        f"Intervals need at least {MIN_SETS_FOR_PHI_CI} complete sets, and are",
        f"approximate below {MIN_SETS_FOR_FULL_PHI_CI}.",
        "",
        "## Reading the results",
        "",
        "The segment inside the window is a positive control, not evidence: the",
        "window was found by looking for imbalance.",
    ]
    if any(s.pooled.n_flagged or s.count.n_flagged for s in summaries.values()):
        lines += ["", "For every flagged set, the checks claim only this:", ""]
        lines.append(f"> {CLAIM_MESSAGE}")

    lines += ["", "## Run details", ""]
    lines += [f"- {key}: {value}" for key, value in metadata.items()]
    return "\n".join(lines) + "\n"


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def require_frozen_tag() -> str:
    """Return the commit hash, or stop unless it is the clean, tagged code."""
    if not _git("tag", "--list", FROZEN_TAG):
        raise SystemExit(f"{FROZEN_TAG} does not exist yet; finish Audit 2 first")
    head = _git("rev-parse", "HEAD")
    # ^{commit} follows an annotated tag to the commit it marks.
    if head != _git("rev-parse", f"{FROZEN_TAG}^{{commit}}"):
        raise SystemExit(f"Run git switch --detach {FROZEN_TAG} first")
    if _git("status", "--porcelain"):
        raise SystemExit("The frozen run needs a clean tree; commit or stash first")
    return head


def frozen_run() -> None:
    """Form the sets, run both checks once and save the report."""
    if REPORT_PATH.exists():
        raise SystemExit(f"{REPORT_PATH.name} already exists; the run is done")
    # Checked before the database is opened, so nothing can be computed early.
    commit = require_frozen_tag()

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        records = load_records(con)
    check_counts(records)

    formation = form_sets(records)
    summaries = summarise_all(formation, master_seed=MASTER_SEED)
    report = format_report(
        summaries,
        n_missing_timestamp=formation.n_missing_timestamp,
        metadata={
            "Git commit": commit,
            "Git tag": FROZEN_TAG,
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
    print(report)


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
