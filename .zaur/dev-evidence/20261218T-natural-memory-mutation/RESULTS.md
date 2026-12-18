# Narrow natural memory mutation proposal

- Date: 2026-12-18
- Branch: `Fase_1C-Inferencia_local_real`
- Base HEAD before commit: `dfc6451375e306dd2c7d324df58b4fea3a9fa826`
- Model: not used; deterministic synthetic fixtures only
- Snapshot: engine diff SHA-256 `36b785275f57ce462072debf8943ec9e8baa683d4e6874774dcaa25acf56107c`

## Checks

- Focused tests: `cd engine && ./.venv/bin/python -m pytest -q tests/plugins/memory/test_zaur_sqlite_provider.py tests/agent/test_zaur_memory_resolver.py tests/agent/test_zaur_memory_response_guard.py` — exit 0, 36 passed.
- Ruff: `cd engine && ./.venv/bin/ruff check agent/inline_tool_executors.py agent/memory_manager.py agent/zaur_memory_response_guard.py plugins/memory/zaur_sqlite/__init__.py tests/agent/test_zaur_memory_resolver.py tests/agent/test_zaur_memory_response_guard.py tests/plugins/memory/test_zaur_sqlite_provider.py` — exit 0.
- `git diff --check` — exit 0.
- `python3 scripts/check_secrets.py` — exit 0; no likely credentials or forbidden files found.
- `python3 scripts/verify_hermes_vendor.py --engine-root <clean temporary engine snapshot>` — exit 0; 27,426 upstream files, 975 intentional exclusions, 338 declared local deltas (26 additions, 312 modifications), 44 EOL normalizations, 27,452 verified files, 246,361,079 bytes, zero unexpected path/content/mode differences.

## Scope and limits

The SQLite provider proposes a patch/removal only for one explicit, leading Spanish or English seat-preference request and exactly one approved same-scope record. It refuses to guess on no match, ambiguity, untrusted provenance, unsupported content, retrieval saturation, or provider errors. The resulting operation still passes through Hermes' native digest-bound approval gate. Focused tests are deterministic unit tests; no Ollama-backed live conversation or approval cycle was run in this check.
