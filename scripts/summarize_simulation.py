"""Summarize the Plan 1 main study into data/derived/performance.csv.

Run from the project root as a module:

    uv run python -m scripts.summarize_simulation
"""

from __future__ import annotations

import csv
import hashlib
import math
from collections.abc import Sequence
from pathlib import Path

import duckdb
import numpy as np
from scripts.run_simulation import (
    DB_PATH,
    GRID_PATH,
    MASTER_SEED,
    N_REPS,
    ROOT,
    Scenario,
    _scenario_settings,
    load_grid,
    require_clean_main,
)

from experimentguard.performance import (
    ALPHA,
    COVERAGE_Z,
    TYPE_I_Z,
    Measure,
    passes_pass_rule,
    peeking_role,
    srm_role,
    summarize_analysis,
    summarize_flags,
)

OUTPUT_PATH = ROOT / "data" / "derived" / "performance.csv"
SCENARIO_COLUMNS = [
    "block",
    "n_per_arm",
    "p0",
    "effect_key",
    "theta",
    "relative_lift",
    "cluster_size",
    "treatment_loss",
    "n_looks",
    "rho",
]
RECORD_COLUMNS = [
    "master_seed",
    "run_commit",
    "python_version",
    "numpy_version",
    "scipy_version",
    "results_sha256",
    "summary_commit",
]
FIELDNAMES = [
    "scenario_id",
    "block",
    "n_per_arm",
    "p0",
    "effect_key",
    "theta",
    "relative_lift",
    "cluster_size",
    "treatment_loss",
    "n_looks",
    "rho",
    "measure",
    "role",
    "value",
    "mcse",
    "n_sim",
    "n_nonfinite",
    "passed",
    "n_nonfinite_look_reps",
    "n_nonfinite_looks",
    *RECORD_COLUMNS,
]


def _summarize_p_values(p_values: list[float | None]) -> tuple[Measure, int]:
    """Compute rejection rate (p < ALPHA) and non-finite count for p-values."""
    arr = np.asarray(
        [math.nan if v is None else float(v) for v in p_values], dtype=float
    )
    n = int(arr.size)
    valid_mask = np.isfinite(arr)
    n_nonfinite = int(np.sum(~valid_mask))
    rejects = valid_mask & (arr < ALPHA)
    rate = float(np.mean(rejects))
    mcse = math.sqrt(rate * (1.0 - rate) / n)
    return Measure(value=rate, mcse=mcse), n_nonfinite


def _result(
    scenario_id: int,
    measure: str,
    m: Measure,
    n_sim: int,
    role: str | None,
    n_nonfinite: int,
    passed: bool | None,
    n_nonfinite_look_reps: int,
    n_nonfinite_looks: int,
) -> dict:
    """Build one output row."""
    return {
        "scenario_id": scenario_id,
        "measure": measure,
        "role": role,
        "value": m.value,
        "mcse": m.mcse,
        "n_sim": n_sim,
        "n_nonfinite": n_nonfinite,
        "passed": passed,
        "n_nonfinite_look_reps": n_nonfinite_look_reps,
        "n_nonfinite_looks": n_nonfinite_looks,
    }


def check_main_run(
    db_path: Path,
    *,
    master_seed: int = MASTER_SEED,
    n_reps: int = N_REPS,
    scenarios: Sequence[Scenario] | None = None,
) -> None:
    """Verify db_path matches the expected main-study metadata and scenarios."""
    expected_scenarios = load_grid(GRID_PATH) if scenarios is None else list(scenarios)
    expected_ids = {s.scenario_id for s in expected_scenarios}

    with duckdb.connect(str(db_path), read_only=True) as con:
        row = con.execute("select master_seed, n_reps from run_info").fetchone()
        if row is None:
            raise ValueError("run_info table is empty")
        stored_seed, stored_n_reps = row
        if stored_seed != master_seed:
            raise ValueError(
                f"master_seed mismatch: expected {master_seed}, got {stored_seed}"
            )
        if stored_n_reps != n_reps:
            raise ValueError(f"n_reps mismatch: expected {n_reps}, got {stored_n_reps}")

        stored_rows = con.execute(
            f"""
            select scenario_id, {", ".join(SCENARIO_COLUMNS)}
            from scenarios
            """
        ).fetchall()
        stored = {r[0]: r[1:] for r in stored_rows}

        if set(stored) != expected_ids:
            missing = sorted(expected_ids - set(stored))
            extra = sorted(set(stored) - expected_ids)
            raise ValueError(f"scenario_id mismatch: missing={missing}, extra={extra}")

        for s in expected_scenarios:
            if stored[s.scenario_id] != _scenario_settings(s):
                raise ValueError(
                    f"scenario {s.scenario_id} settings mismatch: "
                    f"expected {_scenario_settings(s)!r}, got {stored[s.scenario_id]!r}"
                )


def summarize_database(db_path: Path) -> list[dict]:
    """Compute ADEMP performance measures for every scenario in db_path."""
    results: list[dict] = []
    with duckdb.connect(str(db_path), read_only=True) as con:
        n_reps_row = con.execute("select n_reps from run_info").fetchone()
        if n_reps_row is None:
            raise ValueError("run_info table is empty")
        expected_n_reps = int(n_reps_row[0])

        cursor = con.execute(
            f"""
            select scenario_id, {", ".join(SCENARIO_COLUMNS)}
            from scenarios
            order by scenario_id
            """
        )
        scenarios = cursor.fetchall()

        for scenario_id, *values in scenarios:
            scenario = dict(zip(SCENARIO_COLUMNS, values, strict=True))
            block = scenario["block"]
            theta = scenario["theta"]
            cluster_size = scenario["cluster_size"]
            treatment_loss = scenario["treatment_loss"]
            n_looks = scenario["n_looks"]

            rows = con.execute(
                """
                select estimate, standard_error, ci_lower, ci_upper, p_value,
                       srm_flagged, peeking_flagged, pooled_p_value,
                       nonfinite_looks
                from replications
                where scenario_id = ?
                order by rep
                """,
                [scenario_id],
            ).fetchall()

            if len(rows) != expected_n_reps:
                raise ValueError(
                    f"scenario {scenario_id}: expected {expected_n_reps} rows, "
                    f"got {len(rows)}"
                )

            est = [r[0] for r in rows]
            se = [r[1] for r in rows]
            ci_lo = [r[2] for r in rows]
            ci_hi = [r[3] for r in rows]
            p_val = [r[4] for r in rows]
            srm_flags = [r[5] for r in rows]
            peek_flags = [r[6] for r in rows]
            pooled_p_val = [r[7] for r in rows]

            perf = summarize_analysis(
                theta=theta,
                estimate=est,
                standard_error=se,
                ci_lower=ci_lo,
                ci_upper=ci_hi,
                p_value=p_val,
            )
            rej_name = "type_i_error" if theta == 0.0 else "power"

            look_counts = [r[8] for r in rows]
            n_look_reps = sum(1 for c in look_counts if c > 0)
            n_looks_nonfinite = sum(look_counts)

            # Verdicts exist only in the core block (Amendment 13).
            cov_passed: bool | None = None
            rej_passed: bool | None = None
            if block == "core":
                cov_passed = passes_pass_rule(
                    n_hits=round(perf.coverage.value * perf.n_sim),
                    n_sim=perf.n_sim,
                    nominal=0.95,
                    z=COVERAGE_Z,
                )
                if theta == 0.0:
                    rej_passed = passes_pass_rule(
                        n_hits=round(perf.rejection.value * perf.n_sim),
                        n_sim=perf.n_sim,
                        nominal=ALPHA,
                        z=TYPE_I_Z,
                    )

            measures = [
                ("bias", perf.bias, None, 0, None),
                ("empirical_se", perf.empirical_se, None, 0, None),
                ("coverage", perf.coverage, None, perf.n_no_interval, cov_passed),
                (rej_name, perf.rejection, None, perf.n_nonfinite, rej_passed),
                (
                    "srm_rate",
                    summarize_flags(srm_flags),
                    srm_role(treatment_loss=treatment_loss, cluster_size=cluster_size),
                    0,
                    None,
                ),
                (
                    "peeking_rate",
                    summarize_flags(peek_flags),
                    peeking_role(n_looks=n_looks),
                    0,
                    None,
                ),
            ]
            if block == "core" and theta == 0.0:
                pooled_m, pooled_nonfinite = _summarize_p_values(pooled_p_val)
                measures.append(
                    ("pooled_type_i_error", pooled_m, None, pooled_nonfinite, None)
                )

            results.extend(
                scenario
                | _result(
                    scenario_id,
                    name,
                    m,
                    perf.n_sim,
                    role,
                    n_nonfinite,
                    passed,
                    n_look_reps,
                    n_looks_nonfinite,
                )
                for name, m, role, n_nonfinite, passed in measures
            )

    return results


def file_sha256(path: Path) -> str:
    """Return the hex SHA-256 digest of path, refusing if a .wal file sits beside it."""
    wal_path = path.with_name(f"{path.name}.wal")
    if wal_path.exists():
        raise ValueError(
            f"cannot hash {path}: found {wal_path.name} beside it; "
            "close or checkpoint the database first"
        )
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_record(db_path: Path, summary_commit: str) -> dict:
    """Build the seven-field provenance record for a performance.csv run."""
    with duckdb.connect(str(db_path), read_only=True) as con:
        row = con.execute(
            """
            select master_seed, git_commit,
                   python_version, numpy_version, scipy_version
            from run_info
            """
        ).fetchone()
    if row is None:
        raise ValueError("run_info table is empty")
    master_seed, run_commit, python_version, numpy_version, scipy_version = row
    return {
        "master_seed": master_seed,
        "run_commit": run_commit,
        "python_version": python_version,
        "numpy_version": numpy_version,
        "scipy_version": scipy_version,
        "results_sha256": file_sha256(db_path),
        "summary_commit": summary_commit,
    }


def main() -> None:
    """Validate the main-study database and write data/derived/performance.csv."""
    check_main_run(DB_PATH)
    summary_commit = require_clean_main()
    record = run_record(DB_PATH, summary_commit)
    rows = [row | record for row in summarize_database(DB_PATH)]
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
