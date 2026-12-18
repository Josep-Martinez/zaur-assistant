# Canonical Hermes regression shards 3/4 and 4/4 — 2026-12-18

- Branch: `Fase_1C-Inferencia_local_real`.
- Repository HEAD during these executions: `a46381b1a3ea92e320b42c971d19af645da2b3af`.
- Engine source snapshot: `1d55b568`; no `engine/` changes occurred during the shard runs.
- Host: macOS on Apple Silicon (ARM64), pinned `engine/.venv` Python, four workers.
- Runner: `engine/scripts/run_tests.sh`, canonical four-way slice over agent, approval, cron, gateway, SQLite persistence, security, tools, TUI WebSocket and selected Hermes CLI policy/runtime tests.
- Synthetic fixtures only. No personal data, accounts, Ollama inference, image build or Docker runtime was used.

## Shard 3/4

- Command, from `engine/`:
  `HERMES_TEST_WORKERS=4 HERMES_PYTHON="$PWD/.venv/bin/python" bash scripts/run_tests.sh --slice 3/4 --file-timeout 600 tests/agent/ tests/approval/ tests/cron/ tests/gateway/ tests/persistence_sqlite/ tests/security/ tests/tools/ tests/tui_gateway/test_tui_gateway_ws.py tests/hermes_cli/test_zaur_plugin_policy.py tests/hermes_cli/test_relay_shared_metrics_runtime.py tests/hermes_cli/test_shared_metrics_update_stop_reasons.py tests/hermes_cli/test_shared_metrics_desktop.py -q`
- Exit code: `0`.
- Runner completed all 1,223 files; no per-file failures were reported. Runner wall time: 873.1 s; four workers.
- The exact aggregated subtest and platform-skip counts were not retained from the transient terminal output and are intentionally not reconstructed or estimated.

## Shard 4/4

- Command: same canonical command with `--slice 4/4`.
- Exit code: `0`.
- Runner completed all 1,223 files; no per-file failures were reported. Runner wall time: 930.8 s; four workers.
- The runner printed its normal per-file completion and duration summary. Exact aggregated subtest and platform-skip counts were not retained from the transient terminal output and are intentionally not reconstructed or estimated.

## Interpretation and limits

These are successful local macOS ARM64 shards, not hosted CI results. They do not execute Linux- or Windows-only tests; those require their designated CI lanes. Shard 1/4 was rerun on 2026-12-18 against the same `1d55b568` engine snapshot; see `.zaur/dev-evidence/20261218T-canonical-shard-1-current/RESULTS.md` and the saved `stdout.txt`. All four slices therefore have a successful local macOS result against the same engine source snapshot. Shards 3/4 and 4/4 still lack preserved raw stdout and exact aggregate subtest/skip counts; their successful exit codes and completed file counts were recorded from the terminal sessions.
