import subprocess
from pathlib import Path

import pytest
import scripts.run_simulation as run_sim

import experimentguard

REAL_LIBRARY_CHECK = getattr(run_sim, "check_library_source", None)


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def _commit(repo: Path, text: str) -> str:
    (repo / "code.py").write_text(text, encoding="utf-8")
    _git(repo, "add", "code.py")
    _git(repo, "commit", "-m", "change")
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throwaway clone on main whose 'GitHub' is a folder on disk."""
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    _git(tmp_path, "init", "--bare", "--initial-branch=main", str(origin))
    _git(tmp_path, "clone", str(origin), str(work))
    _git(work, "config", "user.email", "test@example.com")
    _git(work, "config", "user.name", "Test")
    _git(work, "config", "commit.gpgsign", "false")
    _git(work, "switch", "-c", "main")
    _commit(work, "one\n")
    _git(work, "push", "-u", "origin", "main")
    monkeypatch.setattr(run_sim, "ROOT", work)
    monkeypatch.setattr(run_sim, "check_library_source", lambda: None, raising=False)
    return work


def test_clean_and_pushed_returns_head_hash(repo: Path):
    expected = _git(repo, "rev-parse", "HEAD")
    assert run_sim.require_clean_main() == expected


def test_behind_github_main_still_passes(repo: Path):
    _commit(repo, "two\n")
    _git(repo, "push", "origin", "main")
    _git(repo, "reset", "--hard", "HEAD~1")
    expected = _git(repo, "rev-parse", "HEAD")

    assert run_sim.require_clean_main() == expected


def test_unpushed_commit_stops(repo: Path):
    _commit(repo, "unpushed\n")

    with pytest.raises(SystemExit, match="origin|ancestor|push|GitHub"):
        run_sim.require_clean_main()


@pytest.mark.parametrize("flag", ["--assume-unchanged", "--skip-worktree"])
def test_hidden_edit_stops(repo: Path, flag: str):
    _git(repo, "update-index", flag, "code.py")
    (repo / "code.py").write_text("hidden edit\n", encoding="utf-8")

    with pytest.raises(SystemExit, match="assume-unchanged|skip-worktree|hidden"):
        run_sim.require_clean_main()


def test_github_unreachable_stops(repo: Path):
    origin = repo.parent / "origin.git"
    origin.rename(repo.parent / "origin_missing.git")

    with pytest.raises(SystemExit, match="fetch|origin|GitHub"):
        run_sim.require_clean_main()


def test_library_source_checks_checkout_src(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    assert REAL_LIBRARY_CHECK is not None

    # Passes with the real ROOT.
    REAL_LIBRARY_CHECK()

    # Stops when ROOT points at an empty folder.
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setattr(run_sim, "ROOT", empty)
    with pytest.raises(SystemExit, match="experimentguard|src|checkout"):
        REAL_LIBRARY_CHECK()


def test_require_clean_main_calls_library_check(
    repo: Path, monkeypatch: pytest.MonkeyPatch
):
    def fail_check():
        raise SystemExit("library imported from wrong location")

    monkeypatch.setattr(run_sim, "check_library_source", fail_check, raising=False)

    with pytest.raises(SystemExit, match="library imported from wrong location"):
        run_sim.require_clean_main()


def test_commit_pushed_to_another_branch_stops(repo: Path):
    _commit(repo, "side\n")
    _git(repo, "push", "origin", "HEAD:side")

    with pytest.raises(SystemExit, match="origin|ancestor|push|GitHub"):
        run_sim.require_clean_main()


def test_library_inside_checkout_but_outside_src_stops(monkeypatch: pytest.MonkeyPatch):
    installed = run_sim.ROOT / ".venv" / "site-packages" / "experimentguard"
    monkeypatch.setattr(experimentguard, "__file__", str(installed / "__init__.py"))

    with pytest.raises(SystemExit, match="experimentguard|src|checkout"):
        REAL_LIBRARY_CHECK()
