# Canonical Hermes regression shard 1/4 — current engine snapshot

- Date: 2026-12-18 (Europe/Madrid).
- Branch: `Fase_1C-Inferencia_local_real`.
- Repository HEAD at run: `2eeb839d`.
- Engine source snapshot: `1d55b568`; the repository commits after that engine snapshot are documentation/evidence only.
- Host: macOS on Apple Silicon (ARM64), pinned `engine/.venv` Python, four workers.
- Synthetic fixtures only. No personal data, accounts, Ollama inference, image build or Docker runtime was used.
- Command, from `engine/`:
  `HERMES_TEST_WORKERS=4 HERMES_PYTHON="$PWD/.venv/bin/python" bash scripts/run_tests.sh --slice 1/4 --file-timeout 600 tests/agent/ tests/approval/ tests/cron/ tests/gateway/ tests/persistence_sqlite/ tests/security/ tests/tools/ tests/tui_gateway/test_tui_gateway_ws.py tests/hermes_cli/test_zaur_plugin_policy.py tests/hermes_cli/test_relay_shared_metrics_runtime.py tests/hermes_cli/test_shared_metrics_update_stop_reasons.py tests/hermes_cli/test_shared_metrics_desktop.py -q`
- Exit code: `0`.
- Result: 1,224 files; 13,093 tests passed; 0 failed; 261 skipped; 100% complete; 852.1 seconds with four workers.
- Platform skips: Linux markers in 53 files; `not macos` markers in one file; Windows markers in 10 files. These require their designated CI lanes.
- Runner output: `stdout.txt` in this directory (135,875 bytes). The repository secret-pattern scanner was applied directly to this log and found no likely secrets.

This rerun uses the same engine source snapshot as shards 2/4, 3/4 and 4/4. It does not validate hosted CI, Linux/Windows, runtime image behavior, Ollama, or native production confinement.
