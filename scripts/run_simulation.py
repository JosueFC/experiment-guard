"""Grid loader, resumable runner and command line for ADEMP Plan 1 (docs/ademp.md)."""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import scipy
import yaml
from scipy.optimize import brentq
from scipy.stats import norm

import experimentguard
from experimentguard.peeking import peeking_check
from experimentguard.proportions import two_proportion_ztest
from experimentguard.simulate import (
    simulate_binary_experiment,
    simulate_peeking_experiment,
)
from experimentguard.srm import srm_check

ROOT = Path(__file__).resolve().parents[1]
GRID_PATH = ROOT / "config" / "grid.yaml"
TINY_GRID_PATH = ROOT / "config" / "grid_tiny.yaml"
DB_PATH = ROOT / "data" / "derived" / "simulation_main.duckdb"
ALPHA = 0.05

# Fixed by the plan. Never use this seed in a test or a trial run.
MASTER_SEED = 20261215
N_REPS = 8_000

# Keep False until Audit 3 passes, so --main-run cannot start early.
MAIN_RUN_ENABLED = False

PILOT_SEED = 20270101
PILOT_REPS = 100
PILOT_DB_PATH = ROOT / "data" / "derived" / "simulation_pilot.duckdb"
PILOT_RUN_ENABLED = False

# A trial run uses another seed and prints no rates.
SMOKE_SEED = 1
SMOKE_REPS = 5


@dataclass(frozen=True, slots=True)
class Scenario:
    """One scenario in the 270-scenario simulation grid."""

    scenario_id: int
    block: str
    n_per_arm: int
    p0: float
    effect_key: str
    theta: float
    relative_lift: float
    cluster_size: int
    treatment_loss: float
    n_looks: int
    rho: float


def _solve_delta(n_per_arm: int, p0: float, power: float) -> float:
    """Solve for the absolute effect delta achieving target power at alpha=0.05."""
    z_alpha = float(norm.ppf(1.0 - ALPHA / 2.0))
    z_beta = float(norm.ppf(power))

    def residual(delta: float) -> float:
        p1 = p0 + delta
        se1 = ((p0 * (1.0 - p0) + p1 * (1.0 - p1)) / n_per_arm) ** 0.5
        return delta - (z_alpha + z_beta) * se1

    return float(brentq(residual, 1e-12, 1.0 - p0 - 1e-12))


def load_grid(path: Path = GRID_PATH) -> list[Scenario]:
    """Expand config/grid.yaml into frozen Scenario dataclasses.

    Validates every computed delta (rounded to 5 decimals) against the YAML table.
    """
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    n_values: list[int] = raw["n_per_arm"]
    p0_values: list[float] = raw["baseline_rates"]
    effect_keys: list[str] = raw["effects_keys"]
    table: dict[int, dict[float, dict[str, float]]] = raw["effects"]

    computed: dict[tuple[int, float, str], float] = {}
    for n in n_values:
        for p0 in p0_values:
            for key in effect_keys:
                if key == "null":
                    delta = 0.0
                elif key in ("d50", "d80"):
                    power = 0.5 if key == "d50" else 0.8
                    delta = _solve_delta(n, p0, power)
                    expected = float(table[n][p0][key])
                    if round(delta, 5) != expected:
                        raise ValueError(
                            f"effects table mismatch for (n={n}, p0={p0}, {key}): "
                            f"computed {round(delta, 5):.5f}, table has {expected:.5f}"
                        )
                else:
                    raise ValueError(f"unknown effect key: {key!r}")
                computed[(n, p0, key)] = delta

    scenarios: list[Scenario] = []
    scenario_id = 1
    for block in raw["blocks"]:
        name: str = block["name"]
        failure_factor: str = block["failure_factor"]
        defaults: dict = block["defaults"]
        levels: list = block["levels"]

        for n in n_values:
            for p0 in p0_values:
                for key in effect_keys:
                    theta = computed[(n, p0, key)]
                    relative_lift = theta / p0
                    for level in levels:
                        params = dict(defaults)
                        if failure_factor != "none":
                            params[failure_factor] = level
                        scenarios.append(
                            Scenario(
                                scenario_id=scenario_id,
                                block=name,
                                n_per_arm=n,
                                p0=p0,
                                effect_key=key,
                                theta=theta,
                                relative_lift=relative_lift,
                                cluster_size=int(params["cluster_size"]),
                                treatment_loss=float(params["treatment_loss"]),
                                n_looks=int(params["n_looks"]),
                                rho=float(params["rho"]),
                            )
                        )
                        scenario_id += 1

    return scenarios


def _init_db(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table if not exists run_info (
            master_seed bigint not null,
            n_reps integer not null,
            git_commit text not null,
            python_version text not null,
            numpy_version text not null,
            scipy_version text not null
        )
        """
    )
    con.execute(
        """
        create table if not exists scenarios (
            scenario_id integer primary key,
            block text not null,
            n_per_arm integer not null,
            p0 double not null,
            effect_key text not null,
            theta double not null,
            relative_lift double not null,
            cluster_size integer not null,
            treatment_loss double not null,
            n_looks integer not null,
            rho double not null
        )
        """
    )
    con.execute(
        """
        create table if not exists replications (
            scenario_id integer not null,
            rep integer not null,
            successes_control integer not null,
            total_control integer not null,
            successes_treatment integer not null,
            total_treatment integer not null,
            estimate double,
            standard_error double,
            ci_lower double,
            ci_upper double,
            p_value double,
            srm_p_value double,
            srm_flagged boolean not null,
            peeking_flagged boolean not null,
            pooled_p_value double,
            stopping_look integer not null,
            nonfinite_looks integer not null,
            primary key (scenario_id, rep)
        )
        """
    )


def _check_or_store_run_info(
    con: duckdb.DuckDBPyConnection,
    *,
    master_seed: int,
    n_reps: int,
    git_commit: str,
) -> None:
    expected = (
        master_seed,
        n_reps,
        git_commit,
        platform.python_version(),
        np.__version__,
        scipy.__version__,
    )
    row = con.execute(
        """
        select master_seed, n_reps, git_commit,
               python_version, numpy_version, scipy_version
        from run_info
        """
    ).fetchone()
    if row is None:
        con.execute("insert into run_info values (?, ?, ?, ?, ?, ?)", list(expected))
        return
    if row != expected:
        raise ValueError(
            f"run_info mismatch: database has {row!r}, expected {expected!r}"
        )


def _insert_replications(
    con: duckdb.DuckDBPyConnection,
    rows: list[tuple],
) -> None:
    con.executemany(
        """
        insert into replications (
            scenario_id, rep,
            successes_control, total_control,
            successes_treatment, total_treatment,
            estimate, standard_error, ci_lower, ci_upper, p_value,
            srm_p_value, srm_flagged, peeking_flagged, pooled_p_value,
            stopping_look, nonfinite_looks
        ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _insert_scenario(con: duckdb.DuckDBPyConnection, scenario: Scenario) -> None:
    con.execute(
        """
        insert into scenarios (
            scenario_id, block, n_per_arm, p0, effect_key, theta,
            relative_lift, cluster_size, treatment_loss, n_looks, rho
        ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            scenario.scenario_id,
            scenario.block,
            scenario.n_per_arm,
            scenario.p0,
            scenario.effect_key,
            scenario.theta,
            scenario.relative_lift,
            scenario.cluster_size,
            scenario.treatment_loss,
            scenario.n_looks,
            scenario.rho,
        ],
    )


def _scenario_settings(s: Scenario) -> tuple:
    return (
        s.block,
        s.n_per_arm,
        s.p0,
        s.effect_key,
        s.theta,
        s.relative_lift,
        s.cluster_size,
        s.treatment_loss,
        s.n_looks,
        s.rho,
    )


def run_grid(
    scenarios: Sequence[Scenario],
    *,
    db_path: Path,
    master_seed: int,
    n_reps: int,
    git_commit: str,
) -> list[int]:
    """Run all scenarios not yet stored in db_path and return their ids."""
    ran_ids: list[int] = []
    with duckdb.connect(str(db_path)) as con:
        # 2. Create the three tables if missing.
        _init_db(con)
        # 3. Write run_info on a new file; otherwise require an exact match.
        _check_or_store_run_info(
            con,
            master_seed=master_seed,
            n_reps=n_reps,
            git_commit=git_commit,
        )

        # 4. Load finished scenarios to check settings and skip completed ones.
        existing_rows = con.execute(
            """
            select scenario_id, block, n_per_arm, p0, effect_key, theta,
                   relative_lift, cluster_size, treatment_loss, n_looks, rho
            from scenarios
            """
        ).fetchall()
        done = {row[0]: row[1:] for row in existing_rows}

        # Check every finished scenario before writing anything new.
        for s in scenarios:
            stored = done.get(s.scenario_id)
            if stored is not None and stored != _scenario_settings(s):
                raise ValueError(
                    f"scenario {s.scenario_id} settings mismatch against database"
                )

        for s in scenarios:
            if s.scenario_id in done:
                continue

            # 5. Create stream, build all rows, then write atomically.
            rng = np.random.default_rng(
                np.random.SeedSequence(master_seed, spawn_key=(s.scenario_id - 1,))
            )
            peeking_flagged = bool(peeking_check(s.n_looks).flagged)
            rep_rows: list[tuple] = []

            for rep in range(1, n_reps + 1):
                if s.n_looks == 1:
                    exp = simulate_binary_experiment(
                        baseline_rate=s.p0,
                        relative_lift=s.relative_lift,
                        n_per_arm=s.n_per_arm,
                        cluster_size=s.cluster_size,
                        treatment_loss=s.treatment_loss,
                        rho=s.rho,
                        seed=rng,
                    )
                    stopping_look = 1
                else:
                    peeking_res = simulate_peeking_experiment(
                        baseline_rate=s.p0,
                        relative_lift=s.relative_lift,
                        n_per_arm=s.n_per_arm,
                        n_looks=s.n_looks,
                        cluster_size=s.cluster_size,
                        treatment_loss=s.treatment_loss,
                        rho=s.rho,
                        seed=rng,
                    )
                    exp = peeking_res.experiment
                    stopping_look = peeking_res.stopping_look
                    nonfinite_looks = peeking_res.nonfinite_looks

                z_res = two_proportion_ztest(
                    successes_control=exp.successes_control,
                    total_control=exp.total_control,
                    successes_treatment=exp.successes_treatment,
                    total_treatment=exp.total_treatment,
                )
                if s.n_looks == 1:
                    nonfinite_looks = 0 if np.isfinite(z_res.p_value) else 1

                srm_res = srm_check((exp.total_control, exp.total_treatment))

                pooled_p_value: float | None = None
                if s.block == "core":
                    pooled_res = two_proportion_ztest(
                        successes_control=exp.successes_control,
                        total_control=exp.total_control,
                        successes_treatment=exp.successes_treatment,
                        total_treatment=exp.total_treatment,
                        pooled=True,
                    )
                    pooled_p_value = float(pooled_res.p_value)

                rep_rows.append(
                    (
                        s.scenario_id,
                        rep,
                        exp.successes_control,
                        exp.total_control,
                        exp.successes_treatment,
                        exp.total_treatment,
                        float(z_res.difference),
                        float(z_res.se),
                        float(z_res.ci_lower),
                        float(z_res.ci_upper),
                        float(z_res.p_value),
                        float(srm_res.p_value),
                        bool(srm_res.flagged),
                        peeking_flagged,
                        pooled_p_value,
                        stopping_look,
                        nonfinite_looks,
                    )
                )

            con.execute("begin transaction")
            try:
                _insert_replications(con, rep_rows)
                _insert_scenario(con, s)
                con.execute("commit")
            except Exception:
                con.execute("rollback")
                raise

            done[s.scenario_id] = _scenario_settings(s)
            ran_ids.append(s.scenario_id)
            # Progress only: a long run shows where it is, never a result.
            print(f"Scenario {s.scenario_id} stored.", flush=True)

    return ran_ids


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def check_library_source() -> None:
    """Stop unless experimentguard was imported from this checkout's src folder."""
    src_dir = (ROOT / "src" / "experimentguard").resolve()
    mod_file = Path(experimentguard.__file__ or "").resolve()
    try:
        mod_file.relative_to(src_dir)
    except ValueError:
        raise SystemExit(
            f"experimentguard was imported from {mod_file}, "
            f"not this checkout's src ({src_dir})"
        ) from None


def require_clean_main() -> str:
    """Return the commit hash, or stop unless on clean, pushed main."""
    check_library_source()
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        raise SystemExit(f"This run must be on main, not {branch}")
    if _git("status", "--porcelain"):
        raise SystemExit("This run needs a clean tree; commit or stash first")

    hidden = [
        line
        for line in _git("ls-files", "-v").splitlines()
        if line and (line[0].islower() or line[0] == "S")
    ]
    if hidden:
        raise SystemExit(
            "Hidden edits detected (assume-unchanged or skip-worktree): "
            f"{', '.join(hidden)}"
        )

    try:
        _git("fetch", "origin", "main")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Could not fetch origin main from GitHub: {exc}") from exc

    try:
        _git("merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(
            "HEAD is not an ancestor of origin/main; push this commit to GitHub first"
        ) from exc

    return _git("rev-parse", "HEAD")


def smoke_run(db_path: Path | None = None) -> list[int]:
    """Run the tiny grid with the test seed and return the numbers run.

    Without db_path the results go to a temporary file that is then removed.
    """
    scenarios = load_grid(TINY_GRID_PATH)
    with tempfile.TemporaryDirectory() as tmp:
        ran = run_grid(
            scenarios,
            db_path=db_path or Path(tmp) / "smoke.duckdb",
            master_seed=SMOKE_SEED,
            n_reps=SMOKE_REPS,
            git_commit="smoke",
        )
    skipped = len(scenarios) - len(ran)
    print(f"Smoke run: {len(ran)} scenarios ran, {skipped} skipped.")
    return ran


def main_run() -> list[int]:
    """Run or resume the full grid with the plan's seed, from clean main."""
    if not MAIN_RUN_ENABLED:
        raise SystemExit("The main run is off until MAIN_RUN_ENABLED is True")
    commit = require_clean_main()
    scenarios = load_grid(GRID_PATH)
    ran = run_grid(
        scenarios,
        db_path=DB_PATH,
        master_seed=MASTER_SEED,
        n_reps=N_REPS,
        git_commit=commit,
    )
    skipped = len(scenarios) - len(ran)
    print(f"Main run: {len(ran)} scenarios ran, {skipped} skipped.")
    return ran


def _remove_db_and_wal(db_path: Path) -> None:
    wal_path = db_path.with_name(f"{db_path.name}.wal")
    db_path.unlink(missing_ok=True)
    wal_path.unlink(missing_ok=True)


def pilot_estimate(total_seconds: float) -> tuple[float, bool]:
    """Extrapolate pilot wall time to the 8,000-rep main study.

    Returns ``(estimated_hours, split)`` where ``split`` is ``True`` only when
    the estimate strictly exceeds 24 hours.
    """
    hours = total_seconds * (N_REPS / PILOT_REPS) / 3600.0
    return hours, hours > 24.0


def pilot_run() -> float:
    """Time all 270 scenarios at 100 reps, delete results unread, return seconds."""
    if not PILOT_RUN_ENABLED:
        raise SystemExit("pilot run is disabled until PILOT_RUN_ENABLED = True.")
    commit = require_clean_main()
    scenarios = load_grid(GRID_PATH)
    _remove_db_and_wal(PILOT_DB_PATH)

    t0 = time.perf_counter()
    try:
        ran = run_grid(
            scenarios,
            db_path=PILOT_DB_PATH,
            master_seed=PILOT_SEED,
            n_reps=PILOT_REPS,
            git_commit=commit,
        )
        elapsed = time.perf_counter() - t0
    finally:
        try:
            _remove_db_and_wal(PILOT_DB_PATH)
        except OSError as exc:
            print(f"Warning: could not delete {PILOT_DB_PATH}: {exc}", flush=True)

    if len(ran) != len(scenarios):
        raise SystemExit(
            f"Pilot incomplete: {len(ran)} of {len(scenarios)} scenarios completed."
        )

    est_hours, split = pilot_estimate(elapsed)
    print(f"Pilot date: {date.today().isoformat()}", flush=True)
    print(f"Pilot total time: {elapsed:.2f} s", flush=True)
    print(f"Estimated main run: {est_hours:.2f} h", flush=True)
    print(f"Split across processes: {split}", flush=True)
    print(f"Git commit: {commit}", flush=True)
    print(f"OS: {platform.platform()}", flush=True)
    print(f"CPU: {platform.processor()}", flush=True)
    print(f"Logical cores: {os.cpu_count()}", flush=True)
    print(f"Python: {platform.python_version()}", flush=True)
    print(f"NumPy: {np.__version__}", flush=True)
    print(f"SciPy: {scipy.__version__}", flush=True)
    print(f"DuckDB: {duckdb.__version__}", flush=True)
    print("Reminder: record system memory from PowerShell.", flush=True)
    return elapsed


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--smoke", action="store_true", help="check that it runs; shows no rates"
    )
    mode.add_argument(
        "--main-run",
        action="store_true",
        help="run or resume the plan's seed, from clean main",
    )
    mode.add_argument(
        "--pilot",
        action="store_true",
        help="time all 270 scenarios at 100 reps and delete results unread",
    )
    args = parser.parse_args(argv)
    if args.smoke:
        smoke_run()
    elif args.pilot:
        pilot_run()
    else:
        main_run()


if __name__ == "__main__":
    main()
