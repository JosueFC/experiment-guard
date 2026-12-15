# Devlog

## 2026-12-14 (Week 1, day 1)

**Done**
- Created the experiment-guard repo on GitHub and initialised it locally with uv (`src/experimentguard`, `__version__ = "0.1.0"`).
- Added pyproject.toml (MIT license, Python >=3.12), a Python .gitignore that also ignores data/raw/, LICENSE and a README stub.
- Installed numpy, scipy and statsmodels, plus pytest, pytest-cov, ruff and pre-commit as dev dependencies.
- First commit and push to main.

**Learned**
- A src/ layout means tests import the installed package, not the folder next to them, so packaging mistakes show up early.
- On Windows, VS Code reads PATH only at startup, so a freshly installed tool needs a full restart.
- A failed `cd` does not stop the following PowerShell lines, which created a stray repo in the parent folder. I removed it.

**Next**
- Add ruff and pre-commit configuration and a GitHub Actions workflow, so CI is green before any real code.

## 2026-12-14 (Week 1, day 2)

**Done**
- Configured ruff (lint and format) and pytest in pyproject.toml.
- Added pre-commit hooks: whitespace, end-of-file, YAML/TOML checks, large files, merge markers and ruff.
- Wrote the first test, a smoke test for `__version__`, and watched it fail before it passed.
- Proved the hooks block a badly formatted file from being committed.
- Opened and merged my first pull request (PR #1) from `chore/day02-tooling`.

**Learned**
- Pytest only collects `test_*.py` files inside the configured `tests/` folder. A test in the wrong folder gives `collected 0 items`, not an error.
- If a pre-commit hook modifies a file, the commit is aborted. Re-stage and commit again. Run `git add` and `git commit` as one pair at a time.
- PR #1 was merged with a regular merge commit instead of a squash. I changed the repository settings so only squash merging is allowed.
- `PRE_COMMIT_HOME` points at filepulse's cache folder. Harmless for now, to revisit.

**Next**
- Add a GitHub Actions workflow that runs ruff and pytest on every push and pull request.
- Then the first real function, test first: the Monte Carlo standard error helper.

## 2026-12-14 (Week 1, day 3)

**Done**
- Added a GitHub Actions workflow running ruff and pytest on Python 3.12 and 3.13, with uv caching.
- Added CHANGELOG.md in Keep a Changelog format, with an Unreleased section.
- Protected `main` with a ruleset: pull request required, both CI checks required, no bypass.
- Proved a direct push to `main` is rejected.

**Learned**
- GitHub only lists a workflow, and its badge, once the file is on the default branch.
- Required checks can only be picked after the workflow has run once.
- `git reset` without `--hard` undoes a commit but keeps working-tree edits.

**Next**
- The first real function, test first: the Monte Carlo standard error helper.
