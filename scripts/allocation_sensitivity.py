"""Sensitivity of dispersion phi to unequal intended arm shares.

Run from the repo root: uv run python -m scripts.allocation_sensitivity
"""

import csv
import math
import numbers
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from experimentguard.countblock import (
    TESTS_PER_SET,
    set_decisions,
    srm_statistics,
)

ROOT = Path(__file__).resolve().parents[1]
SIZES_PATH = ROOT / "data" / "derived" / "upworthy_test_sizes.csv"
SETS_PATH = ROOT / "data" / "derived" / "upworthy_set_level_sets.csv"
SEGMENTS = ("before", "inside", "after")
EXPLORATORY_DROP = ("after", 26)
_MAX_BRACKET_R = 1e15
IMBALANCE_THRESHOLD = 16

# Simulated sets per table row. MCSE is at most 0.16 percentage points.
N_SETS = 100_000
# Never use this seed in a test. Every row uses it, so rows share random draws.
FLAG_SHARE_SEED = 20261228


def _validate_sizes(
    n_arms: Sequence[int] | np.ndarray,
    totals: Sequence[int] | np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    k = np.asarray(n_arms, dtype=float)
    n = np.asarray(totals, dtype=float)
    if k.size == 0 or k.shape != n.shape:
        raise ValueError("n_arms and totals must be non-empty arrays of the same shape")
    if not (np.all(np.isfinite(k)) and np.all(np.isfinite(n))):
        raise ValueError("n_arms and totals must be finite")
    if np.any(k < 2):
        raise ValueError("every test must have at least 2 arms")
    if np.any(n < 1):
        raise ValueError("every test must have total impressions of at least 1")
    return k, n


def _validate_r(r: float) -> float:
    if isinstance(r, bool) or not math.isfinite(r) or r < 0:
        raise ValueError(f"r must be finite and non-negative, got {r!r}")
    return float(r)


def _expected_phi(k: np.ndarray, n: np.ndarray, r: float) -> float:
    df = k - 1.0
    excess = (n - 1.0) * (r / (k + r)) ** 2
    return float(1.0 + np.sum(df * excess) / np.sum(df))


def expected_phi(
    n_arms: Sequence[int] | np.ndarray,
    totals: Sequence[int] | np.ndarray,
    r: float,
) -> float:
    """Expected φ over many tests if one arm's share is (1 + r) times the others'."""
    k, n = _validate_sizes(n_arms, totals)
    return _expected_phi(k, n, _validate_r(r))


def share_excess_for_phi(
    n_arms: Sequence[int] | np.ndarray,
    totals: Sequence[int] | np.ndarray,
    phi: float,
) -> float:
    """The r that gives this expected φ."""
    k, n = _validate_sizes(n_arms, totals)
    if isinstance(phi, bool) or not math.isfinite(phi):
        raise ValueError(f"phi must be finite, got {phi!r}")
    target = float(phi)
    if target < 1.0:
        raise ValueError(f"phi must be at least 1, got {target!r}")
    if target == 1.0:
        return 0.0

    df = k - 1.0
    phi_max = float(np.sum(df * n) / np.sum(df))
    if target >= phi_max:
        raise ValueError(
            f"phi must be below the asymptote {phi_max:.4f} as r -> inf, got {target!r}"
        )

    high = 1.0
    while _expected_phi(k, n, high) < target:
        high *= 2.0
        # Reached only when phi is within rounding error of the asymptote.
        if high > _MAX_BRACKET_R:
            raise ValueError(f"could not bracket r for phi={target!r}")

    return float(
        brentq(
            lambda r: _expected_phi(k, n, r) - target,
            0.0,
            high,
            xtol=1e-12,
            rtol=1e-12,
        )
    )


def expected_flagged_shares(
    n_arms: Sequence[int] | np.ndarray,
    totals: Sequence[int] | np.ndarray,
    r: float,
    *,
    n_sets: int = N_SETS,
    seed: int | np.random.SeedSequence = FLAG_SHARE_SEED,
) -> tuple[float, float]:
    """Return simulated (pooled, count) flagged shares under share excess r."""
    k_f, n_f = _validate_sizes(n_arms, totals)
    if not (np.all(np.floor(k_f) == k_f) and np.all(np.floor(n_f) == n_f)):
        raise ValueError("n_arms and totals must be integers")
    r_f = _validate_r(r)
    if isinstance(n_sets, bool) or not isinstance(n_sets, numbers.Integral):
        raise ValueError(f"n_sets must be a positive integer, got {n_sets!r}")
    if n_sets <= 0:
        raise ValueError(f"n_sets must be positive, got {n_sets!r}")

    k_pool = k_f.astype(int).ravel()
    n_pool = n_f.astype(int).ravel()
    rng = np.random.default_rng(seed)

    # Draw (n_arms, total_impressions) pairs together as in run_count_block.py.
    drawn = rng.integers(len(k_pool), size=(int(n_sets), TESTS_PER_SET))
    arms = k_pool[drawn]
    tots = n_pool[drawn]

    statistics = np.empty(arms.shape, dtype=float)
    for k in np.unique(arms):
        mask = arms == k
        weights = np.ones(int(k), dtype=float)
        weights[-1] = 1.0 + r_f
        shares = weights / weights.sum()
        counts = rng.multinomial(tots[mask], shares)
        statistics[mask] = srm_statistics(counts)

    pooled_flagged, n_imbalanced = set_decisions(statistics, arms - 1)
    count_flagged = n_imbalanced >= IMBALANCE_THRESHOLD
    return float(pooled_flagged.mean()), float(count_flagged.mean())


def load_test_sizes(path: Path = SIZES_PATH) -> tuple[np.ndarray, np.ndarray]:
    """Read (n_arms, total_impressions) arrays from upworthy_test_sizes.csv."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        rows = [(int(row["n_arms"]), int(row["total_impressions"])) for row in reader]
    if not rows:
        raise ValueError(f"no test-size rows found in {path}")
    arr = np.asarray(rows, dtype=int)
    if np.any(arr[:, 0] < 2) or np.any(arr[:, 1] / arr[:, 0] < 5):
        raise ValueError(f"ineligible test sizes found in {path}")
    return arr[:, 0], arr[:, 1]


def _parse_flag(text: str) -> bool:
    # bool("False") is True, so compare the text itself.
    if text == "True":
        return True
    if text == "False":
        return False
    raise ValueError(f"flag must be 'True' or 'False', got {text!r}")


def load_set_rows(path: Path = SETS_PATH) -> list[dict[str, object]]:
    """Read per-set summary rows from upworthy_set_level_sets.csv."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        rows: list[dict[str, object]] = [
            {
                "segment": row["segment"],
                "position": int(row["position"]),
                "sum_x": float(row["sum_x"]),
                "sum_df": int(row["sum_df"]),
                "pooled_flagged": _parse_flag(row["pooled_flagged"]),
                "count_flagged": _parse_flag(row["count_flagged"]),
            }
            for row in reader
        ]
    if not rows:
        raise ValueError(f"no set rows found in {path}")
    return rows


def pooled_phi(rows: Sequence[dict[str, object]]) -> float:
    """Compute pooled φ = ΣX / Σdf across the supplied set rows."""
    if not rows:
        raise ValueError("cannot compute phi for zero sets")
    total_x = sum(float(row["sum_x"]) for row in rows)
    total_df = sum(int(row["sum_df"]) for row in rows)
    if total_df <= 0:
        raise ValueError("total df must be positive")
    return total_x / total_df


@dataclass(frozen=True)
class SensitivityRow:
    """One table row. r and the predicted shares are None when φ is below 1."""

    label: str
    n_sets: int
    sum_df: int
    phi: float
    r: float | None
    pooled_predicted: float | None
    pooled_observed: float
    count_predicted: float | None
    count_observed: float
    note: str


def build_summary_rows(
    n_arms: np.ndarray,
    totals: np.ndarray,
    set_rows: Sequence[dict[str, object]],
) -> list[SensitivityRow]:
    """Return r, predicted and observed flagged shares for each group of sets."""
    drop_seg, drop_pos = EXPLORATORY_DROP
    if not any(
        row["segment"] == drop_seg and row["position"] == drop_pos for row in set_rows
    ):
        raise ValueError(f"expected set ({drop_seg}, {drop_pos}) in set rows")

    groups = [
        (name, [row for row in set_rows if row["segment"] == name], "")
        for name in SEGMENTS
    ]
    groups.append(
        (
            f"{drop_seg} without set {drop_pos}",
            [
                row
                for row in set_rows
                if row["segment"] == drop_seg and row["position"] != drop_pos
            ],
            "exploratory",
        )
    )

    out: list[SensitivityRow] = []
    for label, rows, note in groups:
        phi = pooled_phi(rows)
        r = pooled_predicted = count_predicted = None
        if phi >= 1.0:
            r = share_excess_for_phi(n_arms, totals, phi)
            pooled_predicted, count_predicted = expected_flagged_shares(
                n_arms, totals, r, n_sets=N_SETS, seed=FLAG_SHARE_SEED
            )
        out.append(
            SensitivityRow(
                label=label,
                n_sets=len(rows),
                sum_df=sum(int(row["sum_df"]) for row in rows),
                phi=phi,
                r=r,
                pooled_predicted=pooled_predicted,
                pooled_observed=sum(bool(row["pooled_flagged"]) for row in rows)
                / len(rows),
                count_predicted=count_predicted,
                count_observed=sum(bool(row["count_flagged"]) for row in rows)
                / len(rows),
                note=note,
            )
        )
    return out


def _percent(share: float | None, digits: int) -> str:
    return "n/a" if share is None else f"{100.0 * share:.{digits}f}%"


def format_table(rows: Sequence[SensitivityRow]) -> str:
    """Format sensitivity rows as ASCII text safe on any console."""
    header = (
        f"{'group':<21} {'sets':>4} {'sum_df':>6} {'phi':>8} {'r':>7}"
        f" {'pooled pred':>12} {'pooled obs':>11} {'count pred':>11} {'count obs':>10}"
        "  note"
    )
    lines = [header, "-" * (len(header) + 7)]
    for row in rows:
        line = (
            f"{row.label:<21} {row.n_sets:>4} {row.sum_df:>6} {row.phi:>8.4f}"
            f" {_percent(row.r, 2):>7}"
            f" {_percent(row.pooled_predicted, 1):>12}"
            f" {_percent(row.pooled_observed, 1):>11}"
            f" {_percent(row.count_predicted, 1):>11}"
            f" {_percent(row.count_observed, 1):>10}"
            f"  {row.note}"
        )
        lines.append(line.rstrip())
    lines += [
        "",
        "pred: share of sets flagged if every test had this r "
        f"({N_SETS:,} simulated sets per row, seed {FLAG_SHARE_SEED}).",
        "obs: share of sets flagged in the exploratory run.",
        "The predicted shares are exploratory: they were not in the plan.",
        "Note: upworthy_test_sizes.csv covers the whole exploratory split, so every "
        "segment is compared with the same mix of tests.",
    ]
    return "\n".join(lines)


def main() -> None:
    n_arms, totals = load_test_sizes(SIZES_PATH)
    set_rows = load_set_rows(SETS_PATH)
    rows = build_summary_rows(n_arms, totals, set_rows)
    print(format_table(rows))


if __name__ == "__main__":
    main()
