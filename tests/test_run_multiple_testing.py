"""Tests for the multiple-testing analysis; made-up numbers only."""

import duckdb
import numpy as np
import pytest
from scipy.stats import chi2_contingency
from scripts import run_multiple_testing
from scripts.run_multiple_testing import (
    Experiment,
    click_pvalues,
    count_significant,
    is_eligible,
    load_experiments,
    run_shuffled,
    shuffle_clicks,
    split_groups,
)

BALANCED = (10_000, 10_000)
SRM_FAILURE = (10_000, 9_500)
ENOUGH = (100, 110)
FEW = (3, 2)


# --- click_pvalues -----------------------------------------------------------


@pytest.mark.parametrize(
    ("impressions", "clicks"),
    [
        # A 10% click rate makes a missing no-click cell easy to see.
        pytest.param([1_000, 1_500], [100, 190], id="two-arms"),
        pytest.param([900, 1_000, 1_200, 1_500], [90, 120, 100, 170], id="four-arms"),
    ],
)
def test_pvalues_match_scipy_without_correction(impressions, clicks):
    table = [clicks, np.subtract(impressions, clicks)]
    expected = chi2_contingency(table, correction=False).pvalue

    actual = click_pvalues(impressions, [clicks])

    assert actual[0] == pytest.approx(expected, rel=1e-10)


def test_each_row_gets_its_own_pvalue():
    impressions = [1_000, 1_500]
    rows = [[100, 190], [130, 160], [120, 170]]

    together = click_pvalues(impressions, rows)
    one_by_one = [click_pvalues(impressions, [row])[0] for row in rows]

    np.testing.assert_allclose(together, one_by_one, rtol=1e-12)


def test_same_click_rate_in_every_arm_gives_one():
    assert click_pvalues([1_000, 3_000], [[10, 30]])[0] == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("impressions", "clicks"),
    [
        pytest.param([1_000], [[10]], id="one-arm"),
        pytest.param([1_000, 1_000], [10, 20], id="clicks-not-in-rows"),
        pytest.param([1_000, 1_000], [[10, 20, 30]], id="wrong-number-of-arms"),
        pytest.param([1_000, 0], [[10, 0]], id="empty-arm"),
        pytest.param([1_000, 10], [[10, 11]], id="more-clicks-than-impressions"),
    ],
)
def test_invalid_input_raises_value_error(impressions, clicks):
    with pytest.raises(ValueError):
        click_pvalues(impressions, clicks)


# --- is_eligible -------------------------------------------------------------


@pytest.mark.parametrize(
    ("clicks", "expected"),
    [
        pytest.param([5, 5], True, id="exactly-5"),
        pytest.param([5, 4], False, id="just-below"),
        pytest.param([0, 0], False, id="no-clicks"),
    ],
)
def test_eligibility_limit(clicks, expected):
    # 1,162 matters: dividing first gives slightly less than 5 here.
    assert is_eligible([1_162, 1_162], clicks) is expected


def test_eligibility_uses_expected_clicks_not_observed_ones():
    # 20 clicks over 1,000 and 3,000 impressions: 5 and 15 expected.
    assert is_eligible([1_000, 3_000], [0, 20]) is True
    # 19 clicks: only 4.75 expected in the smaller arm, although it has 10.
    assert is_eligible([1_000, 3_000], [10, 9]) is False


# --- shuffle_clicks ----------------------------------------------------------


def test_shuffle_keeps_the_total_and_never_exceeds_impressions():
    impressions = np.array([20, 40, 100])
    clicks = np.array([15, 30, 45])

    shuffled = shuffle_clicks(
        impressions, clicks, n_repeats=2_000, rng=np.random.default_rng(1)
    )

    assert shuffled.shape == (2_000, 3)
    assert np.all(shuffled.sum(axis=1) == 90)
    assert np.all((shuffled >= 0) & (shuffled <= impressions))


def test_shuffle_shares_clicks_in_proportion_to_impressions():
    # The observed split is reversed, so it must not influence the shuffle.
    shuffled = shuffle_clicks(
        [1_000, 3_000], [190, 10], n_repeats=5_000, rng=np.random.default_rng(2)
    )

    # SD of one draw is about 6 clicks, so 4 standard errors are about 0.35.
    assert shuffled[:, 1].mean() == pytest.approx(150, abs=0.35)


def test_shuffle_is_reproducible():
    first, second = (
        shuffle_clicks(
            [1_000, 3_000], [50, 150], n_repeats=20, rng=np.random.default_rng(3)
        )
        for _ in range(2)
    )
    np.testing.assert_array_equal(first, second)


def test_shuffled_clicks_give_about_five_percent_false_positives():
    impressions = [3_000, 3_500, 4_000, 3_500]
    shuffled = shuffle_clicks(
        impressions, [60, 40, 55, 45], n_repeats=20_000, rng=np.random.default_rng(4)
    )

    rate = np.mean(click_pvalues(impressions, shuffled) < 0.05)

    mcse = np.sqrt(0.05 * 0.95 / 20_000)
    assert abs(rate - 0.05) <= 4 * mcse


# --- count_significant -------------------------------------------------------


def test_counts_match_the_hand_worked_example():
    # Adjusted by hand: Bonferroni 0.04, 0.08, 0.12, 0.16; Holm 0.04, 0.06, 0.06,
    # 0.06; BH 0.04 four times.
    assert count_significant([0.01, 0.02, 0.03, 0.04]) == {
        "uncorrected": 4,
        "bonferroni": 1,
        "holm": 1,
        "bh": 4,
    }


def test_holm_can_find_more_than_bonferroni():
    # Bonferroni: 0.03, 0.06. Holm: 0.03, 0.03.
    assert count_significant([0.015, 0.030]) == {
        "uncorrected": 2,
        "bonferroni": 1,
        "holm": 2,
        "bh": 2,
    }


def test_alpha_is_used():
    assert count_significant([0.01, 0.02, 0.03, 0.04], alpha=0.025)["uncorrected"] == 2


# --- split_groups ------------------------------------------------------------


def test_each_experiment_goes_to_the_right_group():
    ok = Experiment("ok", BALANCED, ENOUGH, False)
    srm = Experiment("srm", SRM_FAILURE, ENOUGH, False)
    few = Experiment("few", BALANCED, FEW, False)
    both = Experiment("both", SRM_FAILURE, FEW, False)
    second_ok = Experiment("a-second-ok", BALANCED, ENOUGH, False)
    inside_srm = Experiment("inside-srm", SRM_FAILURE, ENOUGH, True)
    inside_few = Experiment("inside-few", BALANCED, FEW, True)

    groups = split_groups([ok, srm, few, both, inside_srm, inside_few, second_ok])

    # Each group keeps the input order.
    assert groups.main == [ok, second_ok]
    assert groups.main_with_srm == [ok, srm, second_ok]
    assert groups.inside == [inside_srm]
    assert groups.n_srm_only == 1
    assert groups.n_few_clicks_only == 1
    assert groups.n_both == 1
    assert groups.n_inside_few_clicks == 1


def test_outside_counts_add_up():
    kinds = [(BALANCED, ENOUGH), (SRM_FAILURE, ENOUGH), (BALANCED, FEW)]
    kinds.append((SRM_FAILURE, FEW))
    # 5, 4, 3 and 2 experiments of the four kinds.
    experiments = [
        Experiment(f"{kind}-{i}", impressions, clicks, False)
        for kind, (impressions, clicks) in enumerate(kinds)
        for i in range(5 - kind)
    ]

    groups = split_groups(experiments)

    counts = (groups.n_srm_only, groups.n_few_clicks_only, groups.n_both)
    assert (len(groups.main), *counts) == (5, 4, 3, 2)


# --- run_shuffled ------------------------------------------------------------


def _different_arms(n_experiments):
    """Experiments whose real clicks differ a lot between arms."""
    return [
        Experiment(str(i), (3_000 + i, 3_500, 4_000), (20, 60, 140), False)
        for i in range(n_experiments)
    ]


def test_shuffled_summary_is_close_to_theory():
    summary = run_shuffled(_different_arms(40), n_repeats=2_000, seed=1)

    assert (summary.n_experiments, summary.n_repeats) == (40, 2_000)
    # 40 * 0.05 = 2 false positives on average, with SD sqrt(40 * 0.05 * 0.95).
    sd = np.sqrt(40 * 0.05 * 0.95)
    assert abs(summary.mean_uncorrected - 2) <= 4 * sd / np.sqrt(2_000)
    assert summary.mean_uncorrected_mcse == pytest.approx(sd / np.sqrt(2_000), rel=0.1)
    # At least one false positive: about 4.9% for all three corrections.
    assert set(summary.any_share) == {"bonferroni", "holm", "bh"}
    for method, share in summary.any_share.items():
        assert abs(share - 0.049) <= 4 * np.sqrt(0.049 * 0.951 / 2_000)
        expected_mcse = np.sqrt(share * (1 - share) / 2_000)
        assert summary.any_share_mcse[method] == pytest.approx(expected_mcse)


def test_shuffled_summary_is_reproducible():
    experiments = _different_arms(5)
    first = run_shuffled(experiments, n_repeats=200, seed=2)

    assert run_shuffled(experiments, n_repeats=200, seed=2) == first
    assert run_shuffled(experiments, n_repeats=200, seed=3) != first


def test_identical_experiments_are_shuffled_independently():
    # If they all got the same shuffle, they would be significant together, and
    # Bonferroni would find at least one far less often than 4.9%.
    experiment = Experiment("same", (3_000, 3_500, 4_000), (70, 70, 80), False)
    summary = run_shuffled([experiment] * 40, n_repeats=2_000, seed=4)

    assert summary.any_share["bonferroni"] > 0.02


def test_share_counts_repeats_not_false_positives(monkeypatch):
    # Every p-value is 0, so each repeat has 3 false positives.
    monkeypatch.setattr(
        run_multiple_testing, "click_pvalues", lambda _, clicks: np.zeros(len(clicks))
    )

    summary = run_shuffled(_different_arms(3), n_repeats=10, seed=6)

    assert summary.mean_uncorrected == 3
    assert summary.any_share == {"bonferroni": 1.0, "holm": 1.0, "bh": 1.0}


# --- loading and main --------------------------------------------------------


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "made_up.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute(
            "create table fct_tests as select * from (values"
            " ('t2', false), ('t1', false), ('t3', true)"
            ") as t(test_id, in_flagged_window)"
        )
        # Arms are stored out of order on purpose.
        con.execute(
            "create table fct_arms as select * from (values"
            " ('t2', 'p4', 10000, 300), ('t1', 'p2', 9900, 105),"
            " ('t2', 'p3', 10000, 100), ('t1', 'p1', 10000, 100),"
            " ('t3', 'p5', 10000, 100), ('t3', 'p6', 5000, 90)"
            ") as t(test_id, package_id, impressions, clicks)"
        )
    return path


def test_load_experiments_groups_and_orders_the_arms(db_path):
    assert load_experiments(db_path) == [
        Experiment("t1", (10_000, 9_900), (100, 105), False),
        Experiment("t2", (10_000, 10_000), (100, 300), False),
        Experiment("t3", (10_000, 5_000), (100, 90), True),
    ]


def test_real_mode_prints_the_counts(db_path, monkeypatch, capsys):
    monkeypatch.setattr(run_multiple_testing, "DB_PATH", db_path)

    run_multiple_testing.main(["--real"])
    out = capsys.readouterr().out

    assert "tested in the main result:  2" in out
    main_row = next(line for line in out.splitlines() if "main result)" in line)
    # Only t2 differs clearly between its arms: 1 of 2 for every method.
    assert main_row.count("1 (50.0%)") == 4
    assert "Shuffled" not in out


def test_shuffled_mode_never_tests_the_real_clicks(db_path, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise AssertionError("the real clicks were tested")

    monkeypatch.setattr(run_multiple_testing, "DB_PATH", db_path)
    monkeypatch.setattr(run_multiple_testing, "DEFAULT_N_REPEATS", 50)
    monkeypatch.setattr(run_multiple_testing, "SHUFFLE_SEED", 5)
    monkeypatch.setattr(run_multiple_testing, "real_counts", fail)

    run_multiple_testing.main(["--shuffled"])
    out = capsys.readouterr().out

    assert "2 experiments, 50 repeats" in out
    assert "bonferroni" in out


@pytest.mark.parametrize("argv", [[], ["--shuffled", "--real"]])
def test_exactly_one_mode_is_required(argv):
    with pytest.raises(SystemExit):
        run_multiple_testing.main(argv)
