# Root suite and local CI checks — 34d9d932

- Date: 2026-12-15
- Branch: `Fase_1C-Inferencia_local_real`
- Code/documentation HEAD at execution: `34d9d932` (the tested code did not change from `4ba71c0f`; this commit only updated phase status documents).
- Data: repository fixtures only; no personal data or external model calls.

## Results

| Check | Result | Evidence |
| --- | --- | --- |
| Root ZAUR suite | exit 0; 328 passed, 180 subtests, 15.07 s | `root-suite.log`; `engine/.venv/bin/python -m pytest -q tests` |
| Ruff | exit 0 | `ruff.log`; `engine/.venv/bin/ruff check scripts tests` |
| GitHub policy | exit 0 | `github-policy.log`; `python3 scripts/validate_github_policy.py` |
| Type checking | exit 0 | `ty.log`; `(cd engine && uv run --locked ty check ../scripts)` |
| Secret scan | exit 0 | `secrets.log`; `python3 scripts/check_secrets.py` |
| Whitespace/diff check | exit 0 | `git diff --check` |
| ShellCheck / actionlint | not run; neither executable is installed on this host | `command -v` returned no path |

This does not cover the full canonical Hermes suite, hosted CI, native Linux or AMD64 hardware validation.
