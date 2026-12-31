"""Tests for the command-line interface of scripts/run_simulation.py."""

from pathlib import Path

import pytest
import scripts.run_simulation as run_sim

# Compared here, before the fixture below replaces MASTER_SEED.
SEEDS_DIFFER = run_sim.MASTER_SEED != run_sim.SMOKE_SEED


@pytest.fixture(autouse=True)
def _protect_main_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """No test may use the plan's seed or results file."""
    monkeypatch.setattr(run_sim, "MASTER_SEED", 999)
    monkeypatch.setattr(run_sim, "DB_PATH", tmp_path / "main.duckdb")


def _fake_modes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace both modes with fakes that record which one was called."""
    called: list[str] = []
    monkeypatch.setattr(run_sim, "smoke_run", lambda: called.append("smoke"))
    monkeypatch.setattr(run_sim, "main_run", lambda: called.append("main"))
    return called


def test_smoke_run_uses_same_db_skips_on_second_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    db_path = tmp_path / "smoke.duckdb"

    first = run_sim.smoke_run(db_path=db_path)
    out_first = capsys.readouterr().out
    second = run_sim.smoke_run(db_path=db_path)
    out_second = capsys.readouterr().out

    assert len(first) == 10
    assert "10" in out_first
    assert second == []
    assert "0" in out_second


def test_smoke_settings_use_smoke_seed_and_tiny_grid_leaving_db_path_untouched(
    monkeypatch: pytest.MonkeyPatch,
):
    captured: list[dict] = []

    def fake_run_grid(scenarios, *, db_path, master_seed, n_reps, git_commit):
        captured.append(
            {
                "n_scenarios": len(scenarios),
                "db_path": db_path,
                "master_seed": master_seed,
                "n_reps": n_reps,
                "git_commit": git_commit,
            }
        )
        return [s.scenario_id for s in scenarios]

    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    run_sim.smoke_run()

    assert len(captured) == 1
    call = captured[0]
    assert call["n_scenarios"] == 10
    assert call["master_seed"] == run_sim.SMOKE_SEED
    assert call["n_reps"] == run_sim.SMOKE_REPS
    assert call["db_path"] != run_sim.DB_PATH


def test_main_run_passes_expected_settings_and_all_270_scenarios(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(run_sim, "MAIN_RUN_ENABLED", True)
    captured: list[dict] = []
    fake_commit = "deadbeef1234567890"

    def fake_run_grid(scenarios, *, db_path, master_seed, n_reps, git_commit):
        captured.append(
            {
                "n_scenarios": len(scenarios),
                "db_path": db_path,
                "master_seed": master_seed,
                "n_reps": n_reps,
                "git_commit": git_commit,
            }
        )
        return [s.scenario_id for s in scenarios]

    monkeypatch.setattr(run_sim, "require_clean_main", lambda: fake_commit)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    ran = run_sim.main_run()

    assert len(ran) == 270
    assert len(captured) == 1
    call = captured[0]
    assert call["n_scenarios"] == 270
    assert call["master_seed"] == run_sim.MASTER_SEED
    assert call["n_reps"] == run_sim.N_REPS
    assert call["git_commit"] == fake_commit
    assert call["db_path"] == run_sim.DB_PATH


@pytest.mark.parametrize(
    ("branch", "status_output"),
    [
        ("feat/simulation-runner", ""),
        ("main", " M scripts/run_simulation.py"),
    ],
)
def test_main_run_stops_on_wrong_branch_or_dirty_tree(
    monkeypatch: pytest.MonkeyPatch, branch: str, status_output: str
):
    monkeypatch.setattr(run_sim, "MAIN_RUN_ENABLED", True)
    called = False

    def fake_git(*args: str) -> str:
        if args == ("rev-parse", "--abbrev-ref", "HEAD"):
            return branch
        if args == ("status", "--porcelain"):
            return status_output
        return "deadbeef"

    def fake_run_grid(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(run_sim, "_git", fake_git)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    with pytest.raises(SystemExit):
        run_sim.main_run()

    assert called is False


def test_main_run_is_off_by_default():
    assert run_sim.MAIN_RUN_ENABLED is False


def test_main_run_refuses_when_disabled(monkeypatch: pytest.MonkeyPatch):
    called = False

    def fake_run_grid(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(run_sim, "MAIN_RUN_ENABLED", False)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    with pytest.raises(SystemExit, match="MAIN_RUN_ENABLED"):
        run_sim.main_run()

    assert called is False


@pytest.mark.parametrize("argv", [[], ["--smoke", "--main-run"]])
def test_main_cli_rejects_no_flag_or_both_flags(
    argv: list[str], monkeypatch: pytest.MonkeyPatch
):
    called = _fake_modes(monkeypatch)

    with pytest.raises(SystemExit):
        run_sim.main(argv)

    assert called == []


@pytest.mark.parametrize(
    ("flag", "expected"), [("--smoke", "smoke"), ("--main-run", "main")]
)
def test_each_flag_calls_only_its_own_mode(
    flag: str, expected: str, monkeypatch: pytest.MonkeyPatch
):
    called = _fake_modes(monkeypatch)

    run_sim.main([flag])

    assert called == [expected]


def test_constants_match_the_plan():
    assert run_sim.N_REPS == 8_000
    assert SEEDS_DIFFER
