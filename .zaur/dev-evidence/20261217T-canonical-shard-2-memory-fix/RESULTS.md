# Canonical Hermes regression shard 2/4

- Date: 2026-12-17 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Engine source snapshot: code at `1d55b568` (`engine/tools/memory_tool.py` schema clarification); root docs-only commits were made while the suite ran, with no further engine changes.
- Host: macOS Darwin, Apple Silicon ARM64; pinned engine `.venv` Python via `HERMES_PYTHON`; four workers.
- Exact command, from `engine/`:
  `HERMES_TEST_WORKERS=4 HERMES_PYTHON="$PWD/.venv/bin/python" bash scripts/run_tests.sh --slice 2/4 --file-timeout 600 tests/agent/ tests/approval/ tests/cron/ tests/gateway/ tests/persistence_sqlite/ tests/security/ tests/tools/ tests/tui_gateway/test_tui_gateway_ws.py tests/hermes_cli/test_zaur_plugin_policy.py tests/hermes_cli/test_relay_shared_metrics_runtime.py tests/hermes_cli/test_shared_metrics_update_stop_reasons.py tests/hermes_cli/test_shared_metrics_desktop.py -q`
- Exit code: 0.
- Result: 1,223 files; 13,363 passed; 0 failed; 262 skipped; 100% complete; 1,684.3 seconds wall time; four workers.
- Platform limitation: markers skipped Linux-only tests in 70 files and Windows-only tests in 15 files on Darwin. This does not substitute for Linux or Windows lanes.
- The prior attempt of shard 2 recorded one assertion failure for `tests/tools/test_zaur_memory_test_profile.py::test_memory_schema_guides_natural_user_preference_updates`, which expected the exact phrase `patch the existing USER entry`. The tool schema was clarified, 90 focused tests passed, and this complete rerun passed that file (4 tests).
- This is shard 2/4 only. It does not establish that the complete canonical suite or all platform lanes passed.
