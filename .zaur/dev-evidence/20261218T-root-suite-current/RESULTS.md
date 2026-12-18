# ZAUR root suite on current branch

- Date: 2026-12-18 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- HEAD at execution: `4a3aaf32` (docs-only after runtime code commit `127cf57a`)
- Platform: macOS ARM64, Python 3.15.2 system interpreter and existing `engine/.venv`
- Data: unit tests and synthetic fixtures only

## Root suite

`python3 -m unittest discover -s tests -v` ran 315 tests and failed to import one test module because the global interpreter does not have pytest. No global installation was attempted.

`engine/.venv/bin/python -m unittest discover -s tests -v` then passed: 314 tests, 16.117 seconds, exit 0. This is the root ZAUR suite, not the upstream Hermes canonical suite.

## Canonical Hermes suite attempt

`cd engine && ./.venv/bin/python -m pytest -q tests` launched the full upstream test tree, remained at 0% after about three minutes while consuming roughly 70% CPU, and was interrupted by signaling the exact pytest process. It produced no test failure summary. This attempt is incomplete and is not a pass. Four canonical shards from an earlier engine snapshot `1d55b568` do not cover the current engine change `127cf57a`.

No build, inference or external service was run in this test block.
