"""Tests for unequal-share sensitivity calculations; synthetic data only."""

import csv
import math

import numpy as np
import pytest
from scipy.stats import binom, chi2, ncx2
from scripts import allocation_sensitivity
from scripts.allocation_sensitivity import (
    expected_flagged_shares,
    expected_phi,
    share_excess_for_phi,
)


@pytest.mark.parametrize(
    ("n_arms", "totals"),
    [
        pytest.param([2], [100], id="single-two-arm"),
        pytest.param([2, 5], [1_001, 2_001], id="mixed-arms"),
        pytest.param([3, 4, 6], [500, 14_000, 100_000], id="three-tests"),
    ],
)
def test_zero_excess_gives_exactly_one(n_arms, totals):
    assert expected_phi(n_arms, totals, 0) == 1.0


def test_two_arm_known_value():
    # Amendment 2 mechanism 7: 4*p0*p1 + 4*N*(p1 - 0.5)^2 for p1 = 1.1 / 2.1.
    assert expected_phi([2], [16_500], 0.1) == pytest.approx(38.4127, abs=5e-5)


def test_mixed_arms_pools_sum_x_over_sum_df():
    # Pooling weights by df: (1 * 3.2676 + 4 * 1.7689) / 5 = 2.0687.
    # A plain mean of the two tests would wrongly give 2.5183.
    actual = expected_phi([2, 5], [1_001, 2_001], 0.1)

    assert actual == pytest.approx(2.0687, abs=5e-5)


def test_mixed_arms_matches_multinomial_simulation():
    rng = np.random.default_rng(42)
    n_reps = 20_000
    r = 0.1

    p2 = np.array([1.0, 1.0 + r]) / (2.0 + r)
    p5 = np.array([1.0, 1.0, 1.0, 1.0, 1.0 + r]) / (5.0 + r)
    counts_2 = rng.multinomial(1_001, p2, size=n_reps)
    counts_5 = rng.multinomial(2_001, p5, size=n_reps)

    x_2 = np.sum((counts_2 - 1_001 / 2) ** 2 / (1_001 / 2), axis=1)
    x_5 = np.sum((counts_5 - 2_001 / 5) ** 2 / (2_001 / 5), axis=1)
    phis = (x_2 + x_5) / (1 + 4)

    mean_phi = float(phis.mean())
    mcse = float(phis.std(ddof=1) / math.sqrt(n_reps))
    assert abs(mean_phi - 2.0687) <= 4 * mcse


@pytest.mark.parametrize(
    ("n_arms", "totals", "r"),
    [
        pytest.param([2], [16_500], 0.0, id="two-arm-zero"),
        pytest.param([2], [16_500], 0.01, id="two-arm-small"),
        pytest.param([2], [16_500], 0.1, id="two-arm-point-one"),
        pytest.param([2, 5], [1_001, 2_001], 0.005, id="mixed-tiny"),
        pytest.param([2, 5], [1_001, 2_001], 0.1, id="mixed-point-one"),
        pytest.param([2, 5], [1_001, 2_001], 2.0, id="mixed-large"),
    ],
)
def test_share_excess_inverts_expected_phi(n_arms, totals, r):
    phi = expected_phi(n_arms, totals, r)

    recovered = share_excess_for_phi(n_arms, totals, phi)

    assert recovered == pytest.approx(r, rel=1e-9, abs=1e-11)


def test_phi_one_gives_zero():
    assert share_excess_for_phi([2, 5], [1_001, 2_001], 1.0) == 0.0


@pytest.mark.parametrize("phi", [0.999, 0.5, 0.0, -1.0])
def test_phi_below_one_raises_value_error(phi):
    with pytest.raises(ValueError, match="at least 1"):
        share_excess_for_phi([2, 5], [1_001, 2_001], phi)


def test_phi_at_or_above_asymptote_raises_value_error():
    # For k = [2, 5], N = [1_001, 2_001], asymptote is (1*1001 + 4*2001) / 5 = 1801.
    with pytest.raises(ValueError, match="asymptote"):
        share_excess_for_phi([2, 5], [1_001, 2_001], 1_801.0)


def test_negative_r_and_bad_sizes_raise_value_error():
    with pytest.raises(ValueError):
        expected_phi([2], [1_000], -0.1)
    with pytest.raises(ValueError):
        expected_phi([2, 3], [1_000], 0.1)
    with pytest.raises(ValueError):
        expected_phi([1], [1_000], 0.1)
    with pytest.raises(ValueError):
        expected_phi([], [], 0.1)


def test_main_reads_both_csvs_and_marks_drop_26_exploratory(
    tmp_path, monkeypatch, capsys
):
    sizes_path = tmp_path / "sizes.csv"
    with sizes_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["n_arms", "total_impressions"])
        writer.writerow([2, 1_001])
        writer.writerow([5, 2_001])

    # Pool by sum_x / sum_df, not mean of per-set phi.
    sets_path = tmp_path / "sets.csv"
    with sets_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["segment", "position", "sum_x", "sum_df", "phi"]
            + ["pooled_flagged", "count_flagged"]
        )
        # before: 41.374/20 = 2.0687, which r = 10% gives for these sizes
        writer.writerow(["before", 1, 41.374, 20, 2.0687, False, False])
        # inside: (20 + 160) / (20 + 40) = 3.0000 (mean phi would be 2.5)
        writer.writerow(["inside", 1, 20.0, 20, 1.0, False, True])
        writer.writerow(["inside", 2, 160.0, 40, 4.0, True, True])
        # after: (20 + 100) / (20 + 20) = 3.0000; without set 26: 20/20 = 1.0000
        writer.writerow(["after", 1, 20.0, 20, 1.0, False, False])
        writer.writerow(["after", 26, 100.0, 20, 5.0, True, False])

    monkeypatch.setattr(allocation_sensitivity, "SIZES_PATH", sizes_path)
    monkeypatch.setattr(allocation_sensitivity, "SETS_PATH", sets_path)
    monkeypatch.setattr(allocation_sensitivity, "N_SETS", 2_000)
    monkeypatch.setattr(allocation_sensitivity, "FLAG_SHARE_SEED", 17)

    allocation_sensitivity.main()
    out = capsys.readouterr().out

    sizes = ([2, 5], [1_001, 2_001])
    r_before = share_excess_for_phi(*sizes, 2.0687)
    pooled, count = expected_flagged_shares(*sizes, r_before, n_sets=2_000, seed=17)
    pooled_text, count_text = f"{100 * pooled:.1f}%", f"{100 * count:.1f}%"
    assert pooled_text != count_text

    assert out.isascii()
    lines = out.splitlines()
    before, inside, after, without_26 = (line.split() for line in lines[2:6])
    # Columns: group, sets, sum_df, phi, r, pooled pred, pooled obs, count pred,
    # count obs, note.
    assert before == (
        ["before", "1", "20", "2.0687", "10.00%"]
        + [pooled_text, "0.0%", count_text, "0.0%"]
    )
    assert inside[:4] == ["inside", "2", "60", "3.0000"]
    assert (inside[6], inside[8]) == ("50.0%", "100.0%")
    assert after[:4] == ["after", "2", "40", "3.0000"]
    assert (after[6], after[8]) == ("50.0%", "0.0%")
    assert lines[5].startswith("after without set 26")
    assert without_26[4:8] == ["1", "20", "1.0000", "0.00%"]
    assert (without_26[9], without_26[11]) == ("0.0%", "0.0%")
    assert without_26[-1] == "exploratory"
    assert "not in the plan" in out
    assert "same mix of tests" in out


def test_phi_below_one_prints_na_instead_of_a_prediction(monkeypatch):
    monkeypatch.setattr(allocation_sensitivity, "N_SETS", 100)
    monkeypatch.setattr(allocation_sensitivity, "FLAG_SHARE_SEED", 18)
    flags = {"pooled_flagged": False, "count_flagged": False}
    rows = [
        {"segment": segment, "position": position, "sum_x": 18.0, "sum_df": 20} | flags
        for segment, position in [
            ("before", 1),
            ("inside", 1),
            ("after", 1),
            ("after", 26),
        ]
    ]

    table = allocation_sensitivity.format_table(
        allocation_sensitivity.build_summary_rows(
            np.array([2]), np.array([1_001]), rows
        )
    )

    assert table.splitlines()[2].split()[4:] == ["n/a", "n/a", "0.0%", "n/a", "0.0%"]


@pytest.mark.parametrize("text", ["false", "0", ""])
def test_unexpected_flag_text_raises_value_error(tmp_path, text):
    path = tmp_path / "sets.csv"
    path.write_text(
        "segment,position,sum_x,sum_df,pooled_flagged,count_flagged\n"
        f"after,26,20.0,20,{text},False\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="flag must be"):
        allocation_sensitivity.load_set_rows(path)


def test_phi_just_below_asymptote():
    sizes = ([2, 5], [1_001, 2_001])

    # 1,800.5 is below the maximum of 1,801, so some (huge) r gives it.
    r = share_excess_for_phi(*sizes, 1_800.5)
    assert expected_phi(*sizes, r) == pytest.approx(1_800.5)

    # One float step below the maximum, rounding leaves no usable r.
    with pytest.raises(ValueError, match="bracket"):
        share_excess_for_phi(*sizes, np.nextafter(1_801.0, 0.0))


def test_missing_set_26_raises_value_error():
    rows = [{"segment": "after", "position": 1, "sum_x": 20.0, "sum_df": 20}]
    with pytest.raises(ValueError, match="expected set"):
        allocation_sensitivity.build_summary_rows(
            np.array([2]), np.array([1_001]), rows
        )


# --- expected_flagged_shares ---


def test_expected_flagged_shares_at_zero_matches_nominal_rates():
    n_sets = 10_000
    pooled_nom = 0.01
    count_nom = sum(math.comb(20, j) for j in range(16, 21)) / 2**20
    pooled, count = expected_flagged_shares(
        [2, 3, 4, 5], [1_000, 4_000, 14_000, 30_000], 0.0, n_sets=n_sets, seed=11
    )
    pooled_mcse = math.sqrt(pooled_nom * (1 - pooled_nom) / n_sets)
    count_mcse = math.sqrt(count_nom * (1 - count_nom) / n_sets)
    assert abs(pooled - pooled_nom) <= 4 * pooled_mcse
    assert abs(count - count_nom) <= 4 * count_mcse


def test_expected_flagged_shares_matches_ncx2_formula():
    k, total, r, n_sets = 4, 14_000, 0.03, 5_000
    df = k - 1
    nc = total * df * (r / (k + r)) ** 2
    expected_pooled = float(ncx2.sf(chi2.ppf(0.99, df=20 * df), df=20 * df, nc=20 * nc))
    p_imbal = float(ncx2.sf(chi2.ppf(0.5, df=df), df=df, nc=nc))
    expected_count = float(binom.sf(15, 20, p_imbal))
    pooled, count = expected_flagged_shares([k], [total], r, n_sets=n_sets, seed=12)
    pooled_mcse = math.sqrt(expected_pooled * (1 - expected_pooled) / n_sets)
    count_mcse = math.sqrt(expected_count * (1 - expected_count) / n_sets)
    assert abs(pooled - expected_pooled) <= 4 * pooled_mcse
    assert abs(count - expected_count) <= 4 * count_mcse


def test_expected_flagged_shares_mixed_sizes_match_ncx2_formula():
    # Two kinds of test, equally likely, so a set holds j of the first and 20 - j
    # of the second, with j binomial(20, 0.5).
    k = np.array([3, 5])
    totals = np.array([2_000, 40_000])
    r, n_sets = 0.03, 5_000
    df = k - 1
    nc = totals * df * (r / (k + r)) ** 2

    j = np.arange(21)
    set_df = j * df[0] + (20 - j) * df[1]
    set_nc = j * nc[0] + (20 - j) * nc[1]
    flagged_given_j = ncx2.sf(chi2.ppf(0.99, df=set_df), df=set_df, nc=set_nc)
    expected_pooled = float(np.sum(binom.pmf(j, 20, 0.5) * flagged_given_j))
    p_imbal = float(np.mean(ncx2.sf(chi2.ppf(0.5, df=df), df=df, nc=nc)))
    expected_count = float(binom.sf(15, 20, p_imbal))

    pooled, count = expected_flagged_shares(k, totals, r, n_sets=n_sets, seed=16)

    pooled_mcse = math.sqrt(expected_pooled * (1 - expected_pooled) / n_sets)
    count_mcse = math.sqrt(expected_count * (1 - expected_count) / n_sets)
    assert abs(pooled - expected_pooled) <= 4 * pooled_mcse
    assert abs(count - expected_count) <= 4 * count_mcse


@pytest.mark.parametrize("k", [2, 4, 5])
def test_expected_flagged_shares_large_r_gives_exactly_one(k):
    pooled, count = expected_flagged_shares([k], [14_000], 0.5, n_sets=1_000, seed=13)
    assert pooled == 1.0
    assert count == 1.0


def test_expected_flagged_shares_is_reproducible_with_same_seed():
    first = expected_flagged_shares(
        [2, 4, 5], [1_001, 14_000, 2_001], 0.03, n_sets=500, seed=14
    )
    second = expected_flagged_shares(
        [2, 4, 5], [1_001, 14_000, 2_001], 0.03, n_sets=500, seed=14
    )
    assert first == second


def test_expected_flagged_shares_rejects_invalid_arguments():
    with pytest.raises(ValueError):
        expected_flagged_shares([4], [14_000], -0.01, n_sets=100, seed=15)
    with pytest.raises(ValueError):
        expected_flagged_shares([4], [14_000], 0.01, n_sets=0, seed=15)
    with pytest.raises(ValueError):
        expected_flagged_shares([4], [14_000], 0.01, n_sets=True, seed=15)
    with pytest.raises(ValueError):
        expected_flagged_shares([4], [14_000.5], 0.01, n_sets=100, seed=15)
    with pytest.raises(ValueError):
        expected_flagged_shares([4.5], [14_000], 0.01, n_sets=100, seed=15)
