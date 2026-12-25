"""Tests for the count-only block runner; the frozen master seed is never used."""

import json

import numpy as np
import pytest
from scripts import run_count_block
from scripts.run_count_block import null_checks, passes, run_scenario

from experimentguard.countblock import set_decisions, simulate_statistics

SEED = 1
SIZES = np.array([[2, 900], [3, 4_000], [4, 16_500], [6, 30_000]])


@pytest.mark.parametrize(
    ("n_flagged", "nominal", "expected"),
    [
        (75, 0.01, False),
        (76, 0.01, True),
        (124, 0.01, True),
        (125, 0.01, False),
        (39, 0.0059, False),
        (40, 0.0059, True),
        (78, 0.0059, True),
        (79, 0.0059, False),
    ],
)
def test_pass_rule_boundaries(n_flagged, nominal, expected):
    assert passes(n_flagged, 10_000, nominal) is expected


@pytest.mark.parametrize(
    ("number", "always_two", "mechanism"),
    [
        (271, True, "none"),
        (278, True, "one_broken"),
        (279, False, "none"),
        (286, False, "one_broken"),
    ],
)
def test_run_scenario_uses_the_planned_stream_and_setting(
    number, always_two, mechanism
):
    # Child k - 1 of spawn(286), rebuilt from its index without calling spawn.
    child = np.random.SeedSequence(SEED, spawn_key=(number - 1,))
    rng = np.random.default_rng(child)
    rows = rng.integers(len(SIZES), size=(200, 20))
    totals = SIZES[rows, 1]
    arms = np.full_like(totals, 2) if always_two else SIZES[rows, 0]
    statistics = simulate_statistics(rng, mechanism, arms, totals)
    expected_flagged, expected_imbalanced = set_decisions(statistics, arms - 1)

    flagged, imbalanced = run_scenario(number, SIZES, n_sets=200, master_seed=SEED)

    np.testing.assert_array_equal(flagged, expected_flagged)
    np.testing.assert_array_equal(imbalanced, expected_imbalanced)


# --- Pass rule and saved results ---------------------------------------------


def _decisions(n_pooled: int, n_count: int) -> tuple[np.ndarray, np.ndarray]:
    """Return 10,000 sets per scenario with the given flags in every row."""
    pooled_flagged = np.zeros((16, 10_000), dtype=bool)
    pooled_flagged[:, :n_pooled] = True
    n_imbalanced = np.full((16, 10_000), 15, dtype=np.uint8)
    n_imbalanced[:, :n_count] = 16
    return pooled_flagged, n_imbalanced


def test_null_checks_judges_each_check_separately():
    # 100 pooled flags pass (76-124); 90 count flags fail (40-78).
    checks = null_checks(*_decisions(n_pooled=100, n_count=90))

    assert [(number, check, passed) for number, check, _, _, passed in checks] == [
        (271, "pooled dispersion", True),
        (271, "imbalance count", False),
        (279, "pooled dispersion", True),
        (279, "imbalance count", False),
    ]


@pytest.fixture
def small_run(tmp_path, monkeypatch):
    """Point the script at temporary files, the test seed and 50 sets."""
    sizes_path = tmp_path / "sizes.csv"
    rows = "".join(f"{k},{total}\n" for k, total in SIZES)
    sizes_path.write_text("n_arms,total_impressions\n" + rows, encoding="utf-8")
    monkeypatch.setattr(run_count_block, "SIZES_PATH", sizes_path)
    monkeypatch.setattr(run_count_block, "DECISIONS_PATH", tmp_path / "decisions.npz")
    monkeypatch.setattr(run_count_block, "REPORT_PATH", tmp_path / "report.md")
    monkeypatch.setattr(run_count_block, "MASTER_SEED", SEED)
    monkeypatch.setattr(run_count_block, "N_SETS", 50)
    monkeypatch.setattr(run_count_block, "require_clean_main", lambda: "abc123")
    return tmp_path


def test_frozen_run_saves_every_decision_and_the_report(small_run):
    run_count_block.frozen_run()

    saved = np.load(small_run / "decisions.npz")
    assert saved["scenario"].tolist() == list(range(271, 287))
    assert json.loads(str(saved["metadata"]))["Git commit"] == "abc123"
    for row, number in enumerate(saved["scenario"]):
        flagged, imbalanced = run_scenario(
            int(number), SIZES, n_sets=50, master_seed=SEED
        )
        np.testing.assert_array_equal(saved["pooled_flagged"][row], flagged)
        np.testing.assert_array_equal(saved["n_imbalanced"][row], imbalanced)

    report = (small_run / "report.md").read_text(encoding="utf-8")
    assert "| 271 | 2 | `none` |" in report
    assert "| 286 | drawn | `one_broken` |" in report


def test_frozen_run_refuses_to_run_twice(small_run):
    run_count_block.frozen_run()

    with pytest.raises(SystemExit, match="already exists"):
        run_count_block.frozen_run()


@pytest.mark.parametrize(
    ("branch", "status", "message"),
    [("feat/x", "", "must be on main"), ("main", " M DEVLOG.md", "clean tree")],
)
def test_require_clean_main_stops_the_run(monkeypatch, branch, status, message):
    answers = {"rev-parse": branch, "status": status}
    monkeypatch.setattr(run_count_block, "_git", lambda *args: answers[args[0]])

    with pytest.raises(SystemExit, match=message):
        run_count_block.require_clean_main()


def test_smoke_run_shows_no_rates_and_saves_nothing(small_run, capsys):
    run_count_block.smoke_run()

    assert "0." not in capsys.readouterr().out
    assert not (small_run / "decisions.npz").exists()
    assert not (small_run / "report.md").exists()
