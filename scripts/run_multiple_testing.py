"""Multiple-testing check on Upworthy headline clicks.

The rule was fixed in DEVLOG.md (Day 18, part 1) before any click p-value was
computed. Run from the repo root, the shuffled data first:

    uv run python -m scripts.run_multiple_testing --shuffled
    uv run python -m scripts.run_multiple_testing --real
"""

import argparse
import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
from scipy.stats import chi2

from experimentguard import adjust_pvalues, srm_check

DB_PATH = Path(__file__).resolve().parents[1] / "transform" / "experimentguard.duckdb"
DEFAULT_ALPHA = 0.05
DEFAULT_N_REPEATS = 1_000
SRM_ALPHA = 0.001
# Never use this seed in a test.
SHUFFLE_SEED = 20261229

# The order matters: the shuffle uses a seed.
QUERY = """
select
    arms.test_id,
    tests.in_flagged_window,
    arms.impressions,
    arms.clicks
from fct_arms as arms
join fct_tests as tests using (test_id)
order by arms.test_id, arms.package_id
"""


@dataclass(frozen=True)
class Experiment:
    """One experiment's arm-level counts and whether it falls inside the window."""

    test_id: str
    impressions: tuple[int, ...]
    clicks: tuple[int, ...]
    inside_window: bool


@dataclass(frozen=True)
class Groups:
    """Experiments sorted into the groups fixed in the devlog (Day 18, part 1)."""

    main: list[Experiment]  # outside, passed both checks
    main_with_srm: list[Experiment]  # outside, enough clicks, SRM failures kept in
    inside: list[Experiment]  # inside, enough clicks
    n_srm_only: int
    n_few_clicks_only: int
    n_both: int
    n_inside_few_clicks: int


@dataclass(frozen=True)
class ShuffledSummary:
    """False positives over many repeats of data with no real differences."""

    n_experiments: int
    n_repeats: int
    mean_uncorrected: float  # average number significant without a correction
    mean_uncorrected_mcse: float
    any_share: dict[str, float]  # per correction: share of repeats with at least one
    any_share_mcse: dict[str, float]


def click_pvalues(
    impressions: Sequence[int] | np.ndarray,
    clicks: Sequence[Sequence[int]] | np.ndarray,
) -> np.ndarray:
    """Chi-square p-value for each row of clicks: same click rate in every arm?

    impressions: one experiment, shape (arms,). clicks: shape (rows, arms).
    """
    imp = np.asarray(impressions, dtype=float)
    clk = np.asarray(clicks, dtype=float)
    if imp.ndim != 1 or imp.size < 2:
        raise ValueError(
            f"impressions must be 1D with at least 2 arms, got {imp.shape}"
        )
    if clk.ndim != 2 or clk.shape[1] != imp.size:
        raise ValueError(f"clicks must be 2D with {imp.size} columns, got {clk.shape}")
    if np.any(imp <= 0):
        raise ValueError("every arm must have positive impressions")
    if np.any((clk < 0) | (clk > imp[None, :])):
        raise ValueError("clicks must lie between 0 and impressions for every arm")

    total_imp = float(np.sum(imp))
    total_clk = np.sum(clk, axis=1)
    rate = total_clk / total_imp

    # Build both click and no-click cells (matches chi2_contingency w/o correction).
    exp_clk = rate[:, None] * imp[None, :]
    no_clk = imp[None, :] - clk
    exp_no_clk = (1.0 - rate)[:, None] * imp[None, :]

    stat = np.zeros(clk.shape[0], dtype=float)
    valid = (exp_clk > 0.0) & (exp_no_clk > 0.0)
    ok_rows = np.all(valid, axis=1)
    if np.any(ok_rows):
        x_clk = (clk[ok_rows] - exp_clk[ok_rows]) ** 2 / exp_clk[ok_rows]
        x_no_clk = (no_clk[ok_rows] - exp_no_clk[ok_rows]) ** 2 / exp_no_clk[ok_rows]
        stat[ok_rows] = np.sum(x_clk + x_no_clk, axis=1)

    df = imp.size - 1
    p_values = np.ones(clk.shape[0], dtype=float)
    nonzero_rows = (total_clk > 0) & (total_clk < total_imp)
    p_values[nonzero_rows] = chi2.sf(stat[nonzero_rows], df=df)
    return p_values


def is_eligible(
    impressions: Sequence[int] | np.ndarray,
    clicks: Sequence[int] | np.ndarray,
) -> bool:
    """At least 5 expected clicks in every arm, at the overall click rate."""
    imp = np.asarray(impressions, dtype=int)
    clk = np.asarray(clicks, dtype=int)
    if imp.ndim != 1 or clk.ndim != 1 or imp.shape != clk.shape or imp.size < 2:
        raise ValueError("impressions and clicks must be 1D with the same >= 2 length")
    total_clicks = clk.sum()
    # min(imp) * total_clicks / sum(imp) >= 5, in whole numbers to avoid rounding.
    return bool(total_clicks > 0 and imp.min() * total_clicks >= 5 * imp.sum())


def shuffle_clicks(
    impressions: Sequence[int] | np.ndarray,
    clicks: Sequence[int] | np.ndarray,
    *,
    n_repeats: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Share out the total clicks at random among the arms, n_repeats times."""
    imp = np.asarray(impressions, dtype=int)
    clk = np.asarray(clicks, dtype=int)
    if imp.ndim != 1 or clk.ndim != 1 or imp.shape != clk.shape:
        raise ValueError("impressions and clicks must be 1D with the same shape")
    total_clicks = int(np.sum(clk))
    return rng.multivariate_hypergeometric(imp, total_clicks, size=n_repeats)


def count_significant(
    p_values: Sequence[float] | np.ndarray,
    *,
    alpha: float = DEFAULT_ALPHA,
) -> dict[str, int]:
    """Number significant: uncorrected, Bonferroni, Holm and BH."""
    p = np.asarray(p_values, dtype=float)
    return {
        "uncorrected": int(np.sum(p < alpha)),
        "bonferroni": int(np.sum(adjust_pvalues(p, method="bonferroni") < alpha)),
        "holm": int(np.sum(adjust_pvalues(p, method="holm") < alpha)),
        "bh": int(np.sum(adjust_pvalues(p, method="bh") < alpha)),
    }


def split_groups(experiments: Sequence[Experiment]) -> Groups:
    """Sort experiments into the groups fixed in the devlog (Day 18, part 1)."""
    main: list[Experiment] = []
    main_with_srm: list[Experiment] = []
    inside: list[Experiment] = []
    n_srm_only = 0
    n_few_clicks_only = 0
    n_both = 0
    n_inside_few_clicks = 0

    for exp in experiments:
        enough_clicks = is_eligible(exp.impressions, exp.clicks)
        if exp.inside_window:
            if enough_clicks:
                inside.append(exp)
            else:
                n_inside_few_clicks += 1
            continue

        srm_failed = srm_check(exp.impressions, alpha=SRM_ALPHA).flagged
        if enough_clicks:
            main_with_srm.append(exp)
            if srm_failed:
                n_srm_only += 1
            else:
                main.append(exp)
        elif srm_failed:
            n_both += 1
        else:
            n_few_clicks_only += 1

    return Groups(
        main=main,
        main_with_srm=main_with_srm,
        inside=inside,
        n_srm_only=n_srm_only,
        n_few_clicks_only=n_few_clicks_only,
        n_both=n_both,
        n_inside_few_clicks=n_inside_few_clicks,
    )


def run_shuffled(
    experiments: Sequence[Experiment], *, n_repeats: int, seed: int
) -> ShuffledSummary:
    """Repeat the analysis on data with no real differences between arms."""
    rng = np.random.default_rng(seed)
    p_values = np.empty((n_repeats, len(experiments)))  # rows: repeats

    for j, exp in enumerate(experiments):
        shuffled = shuffle_clicks(
            exp.impressions, exp.clicks, n_repeats=n_repeats, rng=rng
        )
        p_values[:, j] = click_pvalues(exp.impressions, shuffled)

    # Each row is one complete repeat, so the corrections run along rows.
    counts = [count_significant(row) for row in p_values]
    uncorrected = np.array([count["uncorrected"] for count in counts])
    any_share = {
        method: float(np.mean([count[method] > 0 for count in counts]))
        for method in ("bonferroni", "holm", "bh")
    }

    return ShuffledSummary(
        n_experiments=len(experiments),
        n_repeats=n_repeats,
        mean_uncorrected=float(uncorrected.mean()),
        mean_uncorrected_mcse=float(uncorrected.std(ddof=1) / np.sqrt(n_repeats)),
        any_share=any_share,
        any_share_mcse={
            method: float(np.sqrt(share * (1 - share) / n_repeats))
            for method, share in any_share.items()
        },
    )


def real_counts(experiments: Sequence[Experiment]) -> dict[str, int]:
    """Number of experiments significant on the real clicks, for each method."""
    p_values = [click_pvalues(exp.impressions, [exp.clicks])[0] for exp in experiments]
    return count_significant(p_values)


def load_experiments(db_path: Path) -> list[Experiment]:
    """Read every experiment from the dbt marts, in a fixed order."""
    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute(QUERY).fetchall()
    return [
        Experiment(
            test_id=test_id,
            impressions=tuple(row[2] for row in arms),
            clicks=tuple(row[3] for row in arms),
            inside_window=inside_window,
        )
        for (test_id, inside_window), group in itertools.groupby(
            rows, key=lambda row: (row[0], row[1])
        )
        for arms in [list(group)]
    ]


def format_groups(groups: Groups) -> str:
    """Say how many experiments are tested, and why the others are not."""
    n_outside = (
        len(groups.main) + groups.n_srm_only + groups.n_few_clicks_only + groups.n_both
    )
    n_inside = len(groups.inside) + groups.n_inside_few_clicks
    return "\n".join(
        [
            f"Outside the window: {n_outside:,} experiments",
            f"  failed only the SRM check:  {groups.n_srm_only:,}",
            f"  too few clicks only:        {groups.n_few_clicks_only:,}",
            f"  both:                       {groups.n_both:,}",
            f"  tested in the main result:  {len(groups.main):,}",
            f"Inside the window: {n_inside:,} experiments",
            f"  too few clicks:             {groups.n_inside_few_clicks:,}",
            f"  tested:                     {len(groups.inside):,}",
        ]
    )


def format_shuffled(summary: ShuffledSummary) -> str:
    """Format the results for data with no real differences."""
    lines = [
        f"Shuffled clicks: {summary.n_experiments:,} experiments, "
        f"{summary.n_repeats:,} repeats",
        f"  significant without a correction, on average: "
        f"{summary.mean_uncorrected:.1f} (MCSE {summary.mean_uncorrected_mcse:.2f})",
        "  share of repeats with at least one false positive:",
    ]
    lines += [
        f"    {method:<11} {share:.1%} (MCSE {summary.any_share_mcse[method]:.1%})"
        for method, share in summary.any_share.items()
    ]
    return "\n".join(lines)


def format_real(groups: Groups) -> str:
    """Run the three analyses on the real clicks and format the counts."""
    methods = ("uncorrected", "bonferroni", "holm", "bh")
    lines = [f"{'group':<26} {'tested':>6}" + "".join(f" {m:>14}" for m in methods)]
    for label, experiments in (
        ("outside (main result)", groups.main),
        ("outside, SRM kept in", groups.main_with_srm),
        ("inside (illustration only)", groups.inside),
    ):
        counts = real_counts(experiments)
        n = len(experiments)
        cells = "".join(
            f" {f'{counts[m]:,} ({counts[m] / n:.1%})':>14}" for m in methods
        )
        lines.append(f"{label:<26} {n:>6,}{cells}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--shuffled", action="store_true", help="no real differences")
    mode.add_argument("--real", action="store_true", help="the real clicks")
    args = parser.parse_args(argv)

    groups = split_groups(load_experiments(DB_PATH))
    print(format_groups(groups))
    print()
    if args.shuffled:
        summary = run_shuffled(
            groups.main, n_repeats=DEFAULT_N_REPEATS, seed=SHUFFLE_SEED
        )
        print(format_shuffled(summary))
    else:
        print(format_real(groups))


if __name__ == "__main__":
    main()
