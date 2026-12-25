"""Run count-only simulation scenarios 271-286 (docs/ademp.md, Amendment 2)."""

import argparse
import csv
import json
import math
import platform
import subprocess
from pathlib import Path

import numpy as np
import scipy

from experimentguard.countblock import (
    TESTS_PER_SET,
    set_decisions,
    simulate_statistics,
)

ROOT = Path(__file__).resolve().parents[1]
SIZES_PATH = ROOT / "data" / "derived" / "upworthy_test_sizes.csv"
DECISIONS_PATH = ROOT / "data" / "derived" / "count_block_decisions.npz"
REPORT_PATH = ROOT / "docs" / "count_block.md"

# Fixed by the plan. Never use this seed in a test or a trial run.
MASTER_SEED = 20261215
N_SETS = 10_000

# A trial run uses another seed and prints no rates, so nobody sees results
# before the frozen run.
SMOKE_SEED = 1
SMOKE_SETS = 20

FIRST_SCENARIO = 271
LAST_SCENARIO = 286
# Amendment 2, change 3, in the plan's order: scenario numbers depend on it.
MECHANISMS = (
    "none",
    "clumps_2",
    "clumps_10",
    "partial",
    "time_blocks",
    "steady_loss",
    "unequal_shares",
    "one_broken",
)
SCENARIOS: dict[int, tuple[bool, str]] = {
    FIRST_SCENARIO + offset: (always_two, mechanism)
    for offset, (always_two, mechanism) in enumerate(
        (always_two, mech) for always_two in (True, False) for mech in MECHANISMS
    )
}

IMBALANCE_THRESHOLD = 16
NOMINAL_POOLED_ALPHA = 0.01
NOMINAL_COUNT_ALPHA = sum(
    math.comb(TESTS_PER_SET, k) for k in range(IMBALANCE_THRESHOLD, TESTS_PER_SET + 1)
) / (2**TESTS_PER_SET)
PASS_Z = 2.5


def mcse(rate: float, n_sets: int) -> float:
    """Return the Monte Carlo standard error of a simulated rate."""
    return math.sqrt(rate * (1 - rate) / n_sets)


def passes(n_flagged: int, n_sets: int, nominal: float) -> bool:
    """Return True if n_flagged / n_sets lies within 2.5 MCSE of nominal."""
    if n_sets <= 0:
        raise ValueError(f"n_sets must be positive, got {n_sets}")
    if not 0 < nominal < 1:
        raise ValueError(f"nominal must be between 0 and 1, got {nominal}")
    return abs(n_flagged / n_sets - nominal) <= PASS_Z * mcse(nominal, n_sets)


def run_scenario(
    number: int, sizes: np.ndarray, *, n_sets: int, master_seed: int
) -> tuple[np.ndarray, np.ndarray]:
    """Run one count-only scenario and return (pooled_flagged, n_imbalanced)."""
    if number not in SCENARIOS:
        raise ValueError(
            f"Scenario must be between {FIRST_SCENARIO} and {LAST_SCENARIO}, "
            f"got {number}"
        )
    if n_sets <= 0:
        raise ValueError(f"n_sets must be positive, got {n_sets}")

    always_two, mechanism = SCENARIOS[number]
    child = np.random.SeedSequence(master_seed).spawn(LAST_SCENARIO)[number - 1]
    rng = np.random.default_rng(child)

    rows = rng.integers(len(sizes), size=(n_sets, TESTS_PER_SET))
    totals = sizes[rows, 1]
    arms = np.full_like(totals, 2) if always_two else sizes[rows, 0]
    statistics = simulate_statistics(rng, mechanism, arms, totals)
    return set_decisions(statistics, arms - 1)


def run_all(
    sizes: np.ndarray, *, n_sets: int, master_seed: int
) -> tuple[np.ndarray, np.ndarray]:
    """Run every scenario; return two (16, n_sets) arrays in scenario order."""
    results = [
        run_scenario(number, sizes, n_sets=n_sets, master_seed=master_seed)
        for number in SCENARIOS
    ]
    pooled_flagged = np.array([flagged for flagged, _ in results], dtype=bool)
    n_imbalanced = np.array([count for _, count in results], dtype=np.uint8)
    return pooled_flagged, n_imbalanced


def load_sizes(path: Path) -> np.ndarray:
    """Load (n_arms, total_impressions) pairs, one per real Upworthy test."""
    with path.open(newline="", encoding="utf-8") as f:
        rows = [
            (int(row["n_arms"]), int(row["total_impressions"]))
            for row in csv.DictReader(f)
        ]
    if not rows:
        raise ValueError(f"no rows in {path}")
    sizes = np.array(rows)
    if np.any(sizes[:, 0] < 2) or np.any(sizes[:, 1] / sizes[:, 0] < 5):
        raise ValueError(f"ineligible test sizes in {path}")
    return sizes


def null_checks(
    pooled_flagged: np.ndarray, n_imbalanced: np.ndarray
) -> list[tuple[int, str, int, float, bool]]:
    """Return (scenario, check, n_flagged, nominal, passed) for the null cells."""
    n_sets = pooled_flagged.shape[1]
    checks = []
    for row, (number, (_, mechanism)) in enumerate(SCENARIOS.items()):
        if mechanism != "none":
            continue
        n_pooled = int(pooled_flagged[row].sum())
        n_count = int((n_imbalanced[row] >= IMBALANCE_THRESHOLD).sum())
        for check, n_flagged, nominal in (
            ("pooled dispersion", n_pooled, NOMINAL_POOLED_ALPHA),
            ("imbalance count", n_count, NOMINAL_COUNT_ALPHA),
        ):
            passed = passes(n_flagged, n_sets, nominal)
            checks.append((number, check, n_flagged, nominal, passed))
    return checks


def format_report(
    pooled_flagged: np.ndarray, n_imbalanced: np.ndarray, metadata: dict[str, object]
) -> str:
    """Return the Markdown report: firing rates with MCSE, then the pass rule."""
    n_sets = pooled_flagged.shape[1]

    def cell(flags: np.ndarray) -> str:
        rate = float(flags.mean())
        return f"{rate:.4f} ({mcse(rate, n_sets):.4f})"

    lines = [
        "# Count-only block: firing rates of the set-level checks",
        "",
        "Scenarios 271-286 of docs/ademp.md, Amendment 2. Generated by",
        "`scripts/run_count_block.py`; do not edit by hand.",
        "",
        f"Each scenario has {n_sets:,} sets of {TESTS_PER_SET} simulated tests.",
        "Cells show the share of sets flagged, with its Monte Carlo standard error.",
        "",
        "| Scenario | Arms | Mechanism | Pooled dispersion | Imbalance count |",
        "|---|---|---|---|---|",
    ]
    for row, (number, (always_two, mechanism)) in enumerate(SCENARIOS.items()):
        arms = "2" if always_two else "drawn"
        pooled = cell(pooled_flagged[row])
        count = cell(n_imbalanced[row] >= IMBALANCE_THRESHOLD)
        lines.append(f"| {number} | {arms} | `{mechanism}` | {pooled} | {count} |")

    lines += [
        "",
        "## Pass rule on the null cells",
        "",
        f"A check passes if its rate is within {PASS_Z:.2f} MCSE of its nominal",
        "level, using the MCSE at the nominal level.",
        "",
        "| Scenario | Check | Flagged | Rate | Nominal | Result |",
        "|---|---|---|---|---|---|",
    ]
    for number, check, n_flagged, nominal, passed in null_checks(
        pooled_flagged, n_imbalanced
    ):
        result = "pass" if passed else "FAIL"
        lines.append(
            f"| {number} | {check} | {n_flagged:,} | {n_flagged / n_sets:.4f} "
            f"| {nominal:.4f} | {result} |"
        )

    lines += ["", "## Run details", ""]
    lines += [f"- {key}: {value}" for key, value in metadata.items()]
    return "\n".join(lines) + "\n"


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def require_clean_main() -> str:
    """Return the commit hash, or stop unless on main with nothing uncommitted."""
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        raise SystemExit(f"The frozen run must be on main, not {branch}")
    if _git("status", "--porcelain"):
        raise SystemExit("The frozen run needs a clean tree; commit or stash first")
    return _git("rev-parse", "HEAD")


def smoke_run() -> None:
    """Check that every scenario runs, without printing any rate."""
    run_all(load_sizes(SIZES_PATH), n_sets=SMOKE_SETS, master_seed=SMOKE_SEED)
    print(f"All {len(SCENARIOS)} scenarios ran ({SMOKE_SETS} sets each).")
    print("Nothing was saved, and no rates are shown before the frozen run.")


def frozen_run() -> None:
    """Run the plan's scenarios once and save every decision and the report."""
    for path in (DECISIONS_PATH, REPORT_PATH):
        if path.exists():
            raise SystemExit(f"{path.name} already exists; the frozen run is done")
    commit = require_clean_main()

    sizes = load_sizes(SIZES_PATH)
    pooled_flagged, n_imbalanced = run_all(
        sizes, n_sets=N_SETS, master_seed=MASTER_SEED
    )
    metadata = {
        "Git commit": commit,
        "Master seed": MASTER_SEED,
        "Python": platform.python_version(),
        "NumPy": np.__version__,
        "SciPy": scipy.__version__,
        "Test sizes drawn from": f"{len(sizes):,} exploratory tests, none excluded",
    }
    np.savez_compressed(
        DECISIONS_PATH,
        scenario=np.array(list(SCENARIOS)),
        pooled_flagged=pooled_flagged,
        n_imbalanced=n_imbalanced,
        metadata=np.array(json.dumps(metadata)),
    )
    report = format_report(pooled_flagged, n_imbalanced, metadata)
    with REPORT_PATH.open("w", encoding="utf-8", newline="\n") as f:
        f.write(report)
    print(report)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--smoke", action="store_true", help="check that it runs; shows no rates"
    )
    mode.add_argument(
        "--frozen-run",
        action="store_true",
        help="run the plan's seed once, from clean main, and save the results",
    )
    args = parser.parse_args()
    if args.smoke:
        smoke_run()
    else:
        frozen_run()


if __name__ == "__main__":
    main()
