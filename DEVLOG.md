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
