"""Tests that the frozen run stops when it should (Amendment 5, changes 1 and 2).

Every test uses made-up data and a scratch git remote, never GitHub.
"""

import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest
from scripts import run_set_level
from scripts.download_upworthy import sha256_of

from made_up_csv import CSV_NAME, write_csv

FROZEN = "setlevel-frozen-2"
RUN = "setlevel-run-exploratory"
TRANSFORM = Path(__file__).resolve().parents[1] / "transform"


@pytest.fixture
def git(tmp_path):
    """Return a function that runs git in the scratch checkout."""
    root = tmp_path / "checkout"
    root.mkdir()

    def run(*args):
        done = subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    return run


@pytest.fixture
def checkout(tmp_path, monkeypatch, git):
    """Make a checkout that is ready to run, with its own bare remote."""
    root = tmp_path / "checkout"
    remote = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    git("config", "commit.gpgsign", "false")
    git("config", "tag.gpgsign", "false")
    git("remote", "add", "origin", str(remote))

    shutil.copytree(
        TRANSFORM,
        root / "transform",
        ignore=shutil.ignore_patterns("target", "logs", "*.duckdb*"),
    )
    (root / ".gitignore").write_text(
        "data/raw/\ntransform/target/\ntransform/logs/\nlogs/\n*.duckdb\n"
    )
    (root / "docs").mkdir()
    (root / "docs" / "plan.md").write_text("Made-up plan\n")
    raw = root / "data" / "raw" / CSV_NAME
    raw.parent.mkdir(parents=True)
    write_csv(raw)

    git("add", "-A")
    git("commit", "-q", "-m", "frozen code")
    git("tag", "-a", FROZEN, "-m", "frozen")
    git("push", "-q", "origin", "main", FROZEN)

    monkeypatch.setattr(run_set_level, "ROOT", root)
    monkeypatch.setattr(
        run_set_level, "REPORT_PATH", root / "docs" / "upworthy_set_level.md"
    )
    monkeypatch.setattr(
        run_set_level, "SETS_PATH", root / "data" / "derived" / "sets.csv"
    )
    monkeypatch.setattr(run_set_level, "RAW_PATH", raw)
    monkeypatch.setattr(run_set_level, "SHA256", sha256_of(raw))
    # The made-up CSV has 6 tests, 13 arms and 2 flagged tests.
    monkeypatch.setattr(run_set_level, "EXPECTED_COUNTS", (6, 13, 2))
    monkeypatch.setattr(run_set_level, "PUSH_CHECK_WAITS", (0, 0, 0))
    monkeypatch.setattr(run_set_level, "MASTER_SEED", 1)
    # The library is imported from the real checkout, not this scratch one.
    monkeypatch.setattr(run_set_level, "check_library_source", lambda: None)
    return root


@pytest.fixture
def no_data(monkeypatch):
    """Fail the test if the run reaches the data."""

    def reached():
        raise AssertionError("the run reached the data")

    monkeypatch.setattr(run_set_level, "check_raw_file", reached)


@pytest.fixture
def no_statistics(monkeypatch):
    """Fail the test if the run computes a set-level statistic."""

    def computed(*args, **kwargs):
        raise AssertionError("a set-level statistic was computed")

    monkeypatch.setattr(run_set_level, "set_rows", computed)
    monkeypatch.setattr(run_set_level, "summarise_all", computed)


def tags_on_origin(git):
    return git("ls-remote", "--tags", "origin")


# --- The library -------------------------------------------------------------


def test_library_from_this_checkout_is_accepted():
    run_set_level.check_library_source()


def test_library_from_another_checkout_stops_the_run(monkeypatch, tmp_path):
    monkeypatch.setattr(run_set_level, "ROOT", tmp_path)

    with pytest.raises(SystemExit, match="another checkout"):
        run_set_level.check_library_source()


def test_library_installed_in_this_checkouts_venv_stops_the_run(monkeypatch):
    # An installed copy can be older than src, although it is inside the repo.
    installed = run_set_level.ROOT / ".venv" / "experimentguard" / "__init__.py"
    monkeypatch.setattr(run_set_level.experimentguard, "__file__", str(installed))

    with pytest.raises(SystemExit, match="another checkout"):
        run_set_level.check_library_source()


def test_run_checks_the_library_before_anything_else(checkout, monkeypatch, no_data):
    def stop():
        raise SystemExit("library checked")

    # Would also stop the run, but later.
    (checkout / "untracked.txt").write_text("x")
    monkeypatch.setattr(run_set_level, "check_library_source", stop)

    with pytest.raises(SystemExit, match="library checked"):
        run_set_level.frozen_run()


# --- Tags, history and a clean tree: all before the data is opened -----------


def test_missing_frozen_tag_on_origin_stops_the_run(checkout, git, no_data):
    git("push", "-q", "origin", f":refs/tags/{FROZEN}")

    # The tag still exists locally, which must not be enough.
    assert git("tag", "--list", FROZEN) == FROZEN
    with pytest.raises(SystemExit, match="not an annotated tag on GitHub"):
        run_set_level.frozen_run()


def test_lightweight_frozen_tag_stops_the_run(checkout, git, no_data):
    git("push", "-q", "origin", f":refs/tags/{FROZEN}")
    git("tag", "-d", FROZEN)
    git("tag", FROZEN)
    git("push", "-q", "origin", FROZEN)

    with pytest.raises(SystemExit, match="not an annotated tag on GitHub"):
        run_set_level.frozen_run()


def test_commit_after_the_frozen_tag_stops_the_run(checkout, git, no_data):
    (checkout / "docs" / "plan.md").write_text("Changed\n")
    git("commit", "-q", "-am", "later change")
    # Moving only the local tag must not help.
    git("tag", "-f", "-a", FROZEN, "-m", "moved")

    with pytest.raises(SystemExit, match="does not mark the current commit"):
        run_set_level.frozen_run()


@pytest.mark.parametrize("name", ["docs/plan.md", "untracked.txt"])
def test_uncommitted_change_stops_the_run(checkout, name, no_data):
    (checkout / name).write_text("Changed\n")

    with pytest.raises(SystemExit, match="clean tree"):
        run_set_level.frozen_run()


def test_unreachable_origin_stops_the_run(checkout, git, no_data):
    git("remote", "set-url", "origin", str(checkout / "nowhere.git"))

    with pytest.raises(SystemExit, match="cannot be reached"):
        run_set_level.frozen_run()


def test_run_tag_only_on_origin_stops_the_run(checkout, git, no_data):
    git("tag", "-a", RUN, "-m", "run")
    git("push", "-q", "origin", RUN)
    git("tag", "-d", RUN)

    with pytest.raises(SystemExit, match="the run is done"):
        run_set_level.frozen_run()


def test_run_tag_only_in_this_checkout_stops_the_run(checkout, git, no_data):
    git("tag", "-a", RUN, "-m", "run")

    with pytest.raises(SystemExit, match="the run is done"):
        run_set_level.frozen_run()


@pytest.mark.parametrize("output", ["REPORT_PATH", "SETS_PATH"])
def test_output_in_the_folder_stops_the_run(checkout, no_data, output):
    path = getattr(run_set_level, output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("results")

    with pytest.raises(SystemExit, match="already exists"):
        run_set_level.frozen_run()


@pytest.mark.parametrize("output", ["REPORT_PATH", "SETS_PATH"])
def test_output_committed_on_another_branch_stops_the_run(
    checkout, git, no_data, output
):
    path = getattr(run_set_level, output)
    git("switch", "-q", "-c", "results")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("results")
    git("add", "-A")
    git("commit", "-q", "-m", "add results")
    git("switch", "-q", "main")

    assert not path.exists()
    with pytest.raises(SystemExit, match="git history"):
        run_set_level.frozen_run()


def test_output_removed_by_a_merge_still_stops_the_run(checkout, git, no_data):
    # The merge keeps main's files, so a plain git log would skip the report.
    git("switch", "-q", "-c", "results")
    run_set_level.REPORT_PATH.write_text("report")
    git("add", "-A")
    git("commit", "-q", "-m", "add report")
    git("switch", "-q", "main")
    git("merge", "-q", "-s", "ours", "-m", "merge without the report", "results")
    git("branch", "-D", "results")
    git("tag", "-f", "-a", FROZEN, "-m", "frozen")
    git("push", "-q", "-f", "origin", "main", FROZEN)

    with pytest.raises(SystemExit, match="git history"):
        run_set_level.frozen_run()


# --- The data: before the run tag and any statistic --------------------------


def test_missing_raw_file_stops_the_run(checkout, git, no_statistics):
    run_set_level.RAW_PATH.unlink()

    with pytest.raises(SystemExit, match="is missing"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_changed_raw_file_stops_the_run(checkout, git, no_statistics, monkeypatch):
    with run_set_level.RAW_PATH.open("a", encoding="utf-8") as f:
        f.write("\n")
    monkeypatch.setattr(
        run_set_level, "rebuild_marts", lambda path: pytest.fail("dbt was run")
    )

    with pytest.raises(SystemExit, match="published SHA-256"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_raw_file_replaced_during_the_rebuild_stops_the_run(
    checkout, git, no_statistics, monkeypatch
):
    # The counts still match, so only the hash can show that the data changed.
    real_rebuild = run_set_level.rebuild_marts

    def replace_then_rebuild(db_path):
        raw = run_set_level.RAW_PATH
        raw.write_text(raw.read_text("utf-8").replace(",1050,", ",1950,"), "utf-8")
        real_rebuild(db_path)

    monkeypatch.setattr(run_set_level, "rebuild_marts", replace_then_rebuild)

    with pytest.raises(SystemExit, match="published SHA-256"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_failed_dbt_test_stops_the_run(checkout, git, no_statistics, monkeypatch):
    # A missing timestamp fails not_null, as in the audit's case.
    raw = run_set_level.RAW_PATH
    raw.write_text(
        raw.read_text("utf-8").replace("2013-03-01 09:01:00.000", ""), "utf-8"
    )
    monkeypatch.setattr(run_set_level, "SHA256", sha256_of(raw))

    with pytest.raises(SystemExit, match="dbt build failed"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_single_arm_test_stops_the_run(checkout, git, no_statistics, monkeypatch):
    # The report says this cannot be among the excluded tests.
    raw = run_set_level.RAW_PATH
    lines = raw.read_text("utf-8").splitlines(keepends=True)
    raw.write_text("".join(x for x in lines if not x.startswith("10,")), "utf-8")
    monkeypatch.setattr(run_set_level, "SHA256", sha256_of(raw))

    with pytest.raises(SystemExit, match="dbt build failed"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_unexpected_counts_stop_the_run(checkout, git, no_statistics, monkeypatch):
    monkeypatch.setattr(run_set_level, "EXPECTED_COUNTS", (6, 13, 3))

    with pytest.raises(SystemExit, match="Expected"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_rebuild_writes_only_to_the_new_file(checkout, tmp_path):
    # An older database, which the rebuild must neither read nor change.
    old = checkout / "transform" / "experimentguard.duckdb"
    old.write_bytes(b"old marts")
    new = tmp_path / "new.duckdb"

    run_set_level.rebuild_marts(new)

    assert old.read_bytes() == b"old marts"
    with duckdb.connect(str(new), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM fct_tests").fetchone() == (6,)


def test_rebuild_ignores_dbt_environment_variables(checkout, tmp_path, monkeypatch):
    # This variable would point dbt at another project.
    monkeypatch.setenv("DBT_PROJECT_DIR", str(tmp_path / "elsewhere"))

    run_set_level.rebuild_marts(tmp_path / "new.duckdb")

    assert (tmp_path / "new.duckdb").exists()


def test_rebuild_refuses_an_existing_file(checkout, tmp_path):
    existing = tmp_path / "existing.duckdb"
    existing.write_bytes(b"old marts")

    with pytest.raises(SystemExit, match="needs a new file"):
        run_set_level.rebuild_marts(existing)
    assert existing.read_bytes() == b"old marts"


@pytest.mark.parametrize("output", ["REPORT_PATH", "SETS_PATH"])
def test_unwritable_output_stops_the_run(
    checkout, git, no_statistics, monkeypatch, output
):
    # A file stands where the output's folder should be.
    blocked = checkout / "docs" / "plan.md" / "results"
    monkeypatch.setattr(run_set_level, output, blocked)

    with pytest.raises(SystemExit, match="cannot be written"):
        run_set_level.frozen_run()
    assert RUN not in tags_on_origin(git)


def test_writable_check_leaves_nothing_behind(checkout, git):
    run_set_level.check_outputs_writable()

    assert not run_set_level.REPORT_PATH.exists()
    assert not run_set_level.SETS_PATH.exists()
    assert git("status", "--porcelain") == ""


def test_full_disk_stops_the_run_and_leaves_nothing_behind(checkout, monkeypatch):
    class FullDisk:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def write(self, data):
            raise OSError("No space left on device")

    def open_on_full_disk(path, *args, **kwargs):
        path.touch()
        return FullDisk()

    monkeypatch.setattr(Path, "open", open_on_full_disk)

    with pytest.raises(SystemExit, match="cannot be written"):
        run_set_level.check_outputs_writable()
    assert not run_set_level.REPORT_PATH.exists()
    assert not run_set_level.SETS_PATH.exists()


# --- The run tag -------------------------------------------------------------


def test_failed_push_deletes_the_tag_and_computes_nothing(
    checkout, git, no_statistics, monkeypatch
):
    # Reading from origin still works, but pushing to it does not.
    git("remote", "set-url", "--push", "origin", str(checkout / "nowhere.git"))

    with pytest.raises(SystemExit, match="not pushed"):
        run_set_level.frozen_run()

    assert git("tag", "--list", RUN) == ""
    assert not run_set_level.REPORT_PATH.exists()


def break_connection(monkeypatch, *, push_arrives, failed_checks):
    """Lose the reply to the push, then fail this many checks of origin."""
    real_git = run_set_level._git
    checks = iter([True] * failed_checks)
    pushed = []

    def unreliable_git(*args):
        if args[0] == "push":
            pushed.append(True)
            if push_arrives:
                real_git(*args)
            raise subprocess.CalledProcessError(128, args)
        if args[0] == "ls-remote" and pushed and next(checks, False):
            raise subprocess.CalledProcessError(128, args)
        return real_git(*args)

    monkeypatch.setattr(run_set_level, "_git", unreliable_git)


@pytest.mark.parametrize("failed_checks", [0, 2])
def test_run_continues_if_the_push_arrived_but_its_reply_was_lost(
    checkout, git, monkeypatch, failed_checks
):
    break_connection(monkeypatch, push_arrives=True, failed_checks=failed_checks)

    run_set_level.frozen_run()

    assert RUN in tags_on_origin(git)
    assert git("tag", "--list", RUN) == RUN
    assert run_set_level.REPORT_PATH.exists()
    assert run_set_level.SETS_PATH.exists()


@pytest.mark.parametrize("push_arrives", [True, False])
def test_unconfirmed_push_stops_the_run(
    checkout, git, no_statistics, monkeypatch, push_arrives
):
    # Every check fails, so the script cannot know whether the push arrived.
    break_connection(monkeypatch, push_arrives=push_arrives, failed_checks=3)

    with pytest.raises(SystemExit, match="did not confirm"):
        run_set_level.frozen_run()
    assert git("tag", "--list", RUN) == ""


@pytest.mark.parametrize("appears_on_check", [2, 3])
def test_run_continues_if_origin_shows_the_tag_late(
    checkout, git, monkeypatch, appears_on_check
):
    # The reply is lost while origin is still processing the push, so the first
    # checks are answered but don't show the tag yet.
    real_git = run_set_level._git
    delayed_push = []
    checks = []

    def slow_origin(*args):
        if args[0] == "push":
            delayed_push.append(args)
            raise subprocess.CalledProcessError(128, args)
        if args[0] == "ls-remote" and delayed_push:
            checks.append(args)
            if len(checks) == appears_on_check:
                real_git(*delayed_push[0])
        return real_git(*args)

    monkeypatch.setattr(run_set_level, "_git", slow_origin)

    run_set_level.frozen_run()

    assert RUN in tags_on_origin(git)
    assert git("tag", "--list", RUN) == RUN
    assert run_set_level.REPORT_PATH.exists()
    assert run_set_level.SETS_PATH.exists()


def test_tag_not_shown_and_then_origin_unreachable_is_unconfirmed(
    checkout, git, no_statistics, monkeypatch
):
    # The first check doesn't show the tag, but it could still arrive later.
    real_git = run_set_level._git
    checks = []

    def origin_goes_away(*args):
        if args[0] == "push":
            checks.append("pushed")
            raise subprocess.CalledProcessError(128, args)
        if args[0] == "ls-remote" and checks:
            checks.append("checked")
            if checks.count("checked") > 1:
                raise subprocess.CalledProcessError(128, args)
        return real_git(*args)

    monkeypatch.setattr(run_set_level, "_git", origin_goes_away)

    with pytest.raises(SystemExit, match="did not confirm"):
        run_set_level.frozen_run()
    assert git("tag", "--list", RUN) == ""


def test_run_claimed_elsewhere_at_the_same_moment_stops_the_run(
    checkout, git, no_statistics, monkeypatch
):
    real_git = run_set_level._git

    def beaten_to_it(*args):
        if args[0] == "push":
            # Same name and commit, but another tag object.
            git("tag", "-a", "other", "-m", "run on another computer")
            git("push", "-q", "origin", f"refs/tags/other:refs/tags/{RUN}")
        return real_git(*args)

    monkeypatch.setattr(run_set_level, "_git", beaten_to_it)

    with pytest.raises(SystemExit, match="not pushed"):
        run_set_level.frozen_run()
    assert git("tag", "--list", RUN) == ""


def test_each_attempt_makes_a_different_tag_object(checkout, git, monkeypatch):
    # Same commit, author and second: without something unique in the message,
    # two attempts would make the same object and both would claim the run.
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-12-27T12:00:00+00:00")
    objects = set()
    for _ in range(2):
        run_set_level.claim_run(git("rev-parse", "HEAD"))
        objects.add(git("rev-parse", f"refs/tags/{RUN}"))
        git("tag", "-d", RUN)
        git("push", "-q", "origin", f":refs/tags/{RUN}")

    assert len(objects) == 2


def test_run_tag_is_on_origin_before_the_first_statistic(checkout, git, monkeypatch):
    def check_tag(*args, **kwargs):
        # The peeled line gives the commit that an annotated tag marks.
        expected = f"{git('rev-parse', 'HEAD')}\trefs/tags/{RUN}^{{}}"
        assert expected in tags_on_origin(git)
        raise KeyboardInterrupt

    # The per-set results are the first statistics to be computed.
    monkeypatch.setattr(run_set_level, "set_rows", check_tag)

    with pytest.raises(KeyboardInterrupt):
        run_set_level.frozen_run()

    # The run crashed after the tag was pushed, so it still counts as made.
    assert not run_set_level.REPORT_PATH.exists()
    with pytest.raises(SystemExit, match="the run is done"):
        run_set_level.frozen_run()


def test_deleting_the_report_does_not_allow_a_second_run(checkout, git):
    run_set_level.frozen_run()
    report = run_set_level.REPORT_PATH.read_text(encoding="utf-8")
    assert f"- Git commit: {git('rev-parse', 'HEAD')}" in report
    assert f"- Raw file SHA-256: {run_set_level.SHA256}" in report

    # The audit's case: delete the results, and here the local tag too.
    run_set_level.REPORT_PATH.unlink()
    run_set_level.SETS_PATH.unlink()
    git("tag", "-d", RUN)

    with pytest.raises(SystemExit, match="the run is done"):
        run_set_level.frozen_run()
