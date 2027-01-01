from datetime import date
from pathlib import Path

import pytest
import scripts.run_simulation as run_sim

# Read here, before the fixture below replaces them.
REAL_SEED = run_sim.PILOT_SEED
REAL_PILOT_PATH = run_sim.PILOT_DB_PATH
REAL_MAIN_PATH = run_sim.DB_PATH


@pytest.fixture(autouse=True)
def _never_run_a_real_pilot(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    def refuse(*args, **kwargs):
        raise AssertionError("a test reached the real run_grid")

    monkeypatch.setattr(run_sim, "run_grid", refuse)
    monkeypatch.setattr(run_sim, "require_clean_main", lambda: "abc1234")
    monkeypatch.setattr(run_sim, "PILOT_SEED", 1)
    monkeypatch.setattr(run_sim, "DB_PATH", tmp_path / "main.duckdb")
    monkeypatch.setattr(run_sim, "PILOT_DB_PATH", tmp_path / "pilot.duckdb")


def test_pilot_constants_match_the_plan():
    assert REAL_SEED == 20270101
    assert REAL_PILOT_PATH.name == "simulation_pilot.duckdb"
    assert REAL_PILOT_PATH != REAL_MAIN_PATH


def test_pilot_run_leaves_the_main_results_file_alone(
    monkeypatch: pytest.MonkeyPatch,
):
    run_sim.DB_PATH.write_text("main results", encoding="utf-8")

    def fake_run_grid(scenarios, **kwargs):
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    run_sim.pilot_run()

    assert run_sim.DB_PATH.read_text(encoding="utf-8") == "main results"


def test_pilot_run_does_not_start_if_the_clean_main_check_fails(
    monkeypatch: pytest.MonkeyPatch,
):
    called: list[str] = []

    def dirty_tree():
        raise SystemExit("needs a clean tree")

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "require_clean_main", dirty_tree)
    monkeypatch.setattr(run_sim, "run_grid", lambda *a, **k: called.append("run"))

    with pytest.raises(SystemExit, match="clean tree"):
        run_sim.pilot_run()

    assert called == []


def test_pilot_run_disabled_by_default():
    assert run_sim.PILOT_RUN_ENABLED is False
    with pytest.raises(SystemExit, match="PILOT_RUN_ENABLED"):
        run_sim.pilot_run()


def test_pilot_run_passes_expected_settings_once(monkeypatch: pytest.MonkeyPatch):
    calls: list[dict] = []

    def fake_run_grid(scenarios, **kwargs):
        calls.append({"scenarios": list(scenarios), **kwargs})
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    run_sim.pilot_run()

    assert len(calls) == 1
    call = calls[0]
    assert len(call["scenarios"]) == 270
    assert call["n_reps"] == 100
    assert call["master_seed"] == 1
    assert call["db_path"] == run_sim.PILOT_DB_PATH
    assert call["git_commit"] == "abc1234"


def test_pilot_run_times_with_perf_counter(monkeypatch: pytest.MonkeyPatch):
    ticks = iter([100.0, 460.0])

    def fake_run_grid(scenarios, **kwargs):
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)
    monkeypatch.setattr(run_sim.time, "perf_counter", lambda: next(ticks))

    elapsed = run_sim.pilot_run()
    assert elapsed == 360.0


@pytest.mark.parametrize(
    ("seconds", "expected_hours", "expected_split"),
    [
        (360.0, 8.0, False),
        (1080.0, 24.0, False),
        (1081.0, 1081.0 * 80 / 3600.0, True),
    ],
)
def test_pilot_estimate(seconds: float, expected_hours: float, expected_split: bool):
    hours, split = run_sim.pilot_estimate(seconds)
    assert hours == pytest.approx(expected_hours)
    assert split is expected_split


def test_pilot_run_deletes_leftover_files_before_calling_run_grid(
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = run_sim.PILOT_DB_PATH
    wal_path = db_path.with_name(f"{db_path.name}.wal")
    db_path.write_text("stale", encoding="utf-8")
    wal_path.write_text("stale wal", encoding="utf-8")

    existed_when_called: dict[str, bool] = {}

    def fake_run_grid(scenarios, **kwargs):
        existed_when_called["db"] = db_path.exists()
        existed_when_called["wal"] = wal_path.exists()
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    run_sim.pilot_run()

    assert existed_when_called == {"db": False, "wal": False}


@pytest.mark.parametrize(
    "outcome",
    ["success", RuntimeError("boom"), KeyboardInterrupt()],
)
def test_pilot_run_cleans_up_db_and_wal_after_every_attempt(
    monkeypatch: pytest.MonkeyPatch, outcome: str | BaseException
):
    db_path = run_sim.PILOT_DB_PATH
    wal_path = db_path.with_name(f"{db_path.name}.wal")

    def fake_run_grid(scenarios, **kwargs):
        db_path.write_text("data", encoding="utf-8")
        wal_path.write_text("wal", encoding="utf-8")
        if isinstance(outcome, BaseException):
            raise outcome
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    if isinstance(outcome, BaseException):
        with pytest.raises(type(outcome)):
            run_sim.pilot_run()
    else:
        run_sim.pilot_run()

    assert not db_path.exists()
    assert not wal_path.exists()


def test_pilot_run_raises_system_exit_when_incomplete(monkeypatch: pytest.MonkeyPatch):
    def fake_run_grid(scenarios, **kwargs):
        return list(range(1, 270))  # only 269 scenarios

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    with pytest.raises(SystemExit, match="269 of 270"):
        run_sim.pilot_run()


def test_cli_pilot_flag_calls_only_pilot(monkeypatch: pytest.MonkeyPatch):
    called: list[str] = []

    monkeypatch.setattr(run_sim, "pilot_run", lambda: called.append("pilot") or 0.0)
    monkeypatch.setattr(run_sim, "smoke_run", lambda: called.append("smoke"))
    monkeypatch.setattr(run_sim, "main_run", lambda: called.append("main"))

    run_sim.main(["--pilot"])
    assert called == ["pilot"]

    with pytest.raises(SystemExit):
        run_sim.main(["--pilot", "--smoke"])
    with pytest.raises(SystemExit):
        run_sim.main(["--pilot", "--main-run"])


def test_pilot_run_prints_and_returns_time_if_final_delete_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    calls = 0

    def fake_remove(_path: Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("file locked")

    ticks = iter([100.0, 460.0])

    def fake_run_grid(scenarios, **kwargs):
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "_remove_db_and_wal", fake_remove)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)
    monkeypatch.setattr(run_sim.time, "perf_counter", lambda: next(ticks))

    elapsed = run_sim.pilot_run()

    assert elapsed == 360.0
    out = capsys.readouterr().out
    assert "360.00" in out
    assert "could not delete" in out.lower()


def test_pilot_run_preserves_run_grid_error_when_final_delete_also_fails(
    monkeypatch: pytest.MonkeyPatch,
):
    calls = 0

    def fake_remove(_path: Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("delete failed")

    def fake_run_grid(scenarios, **kwargs):
        raise RuntimeError("grid exploded")

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "_remove_db_and_wal", fake_remove)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    with pytest.raises(RuntimeError, match="grid exploded"):
        run_sim.pilot_run()


def test_pilot_run_never_calls_run_grid_when_first_delete_fails(
    monkeypatch: pytest.MonkeyPatch,
):
    called = False

    def fake_remove(_path: Path) -> None:
        raise OSError("cannot clear stale file")

    def fake_run_grid(scenarios, **kwargs):
        nonlocal called
        called = True
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "_remove_db_and_wal", fake_remove)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)

    with pytest.raises(OSError, match="cannot clear stale file"):
        run_sim.pilot_run()

    assert called is False


def test_pilot_run_printout_includes_date_and_memory_reminder(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    def fake_run_grid(scenarios, **kwargs):
        return list(range(1, 271))

    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", fake_run_grid)
    monkeypatch.setattr(run_sim.platform, "processor", lambda: "FakeCPU 9000")

    run_sim.pilot_run()

    out = capsys.readouterr().out
    assert "FakeCPU 9000" in out
    assert date.today().isoformat() in out
    assert "memory" in out.lower()


def test_incomplete_pilot_prints_no_estimate(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr(run_sim, "PILOT_RUN_ENABLED", True)
    monkeypatch.setattr(run_sim, "run_grid", lambda *args, **kwargs: [1, 2, 3])

    with pytest.raises(SystemExit, match="incomplete"):
        run_sim.pilot_run()

    assert "Estimated" not in capsys.readouterr().out
