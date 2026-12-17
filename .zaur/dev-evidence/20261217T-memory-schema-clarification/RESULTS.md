# ZAUR memory schema clarification

- Date: 2026-12-17 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Source before commit: `03b40629`
- Purpose: make the memory tool schema state the expected operation explicitly for corrections to a saved USER preference.
- Change: the preference correction instruction now says to `patch the existing USER entry`, while retaining the original target, exact old text, and digest-bound native approval requirements.
- Targeted command, from `engine/`:
  `HERMES_PYTHON="$PWD/.venv/bin/python" bash scripts/run_tests.sh tests/tools/test_zaur_memory_test_profile.py tests/tools/test_memory_patch_action.py tests/tools/test_memory_tool.py -q`
- Result: exit 0; 3 files, 90 tests passed, 0 failed.
- Provenance: `python3 scripts/verify_hermes_vendor.py --engine-root <clean detached worktree>/engine` passed against pin `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, tree `2ff79868c0292a25e97655bb836fc5d36c1839a8`; 27,426 upstream files, 975 exclusions, 337 declared local deltas, 44 EOL normalizations, 27,452 verified files, 246,339,488 bytes.
- Secret scan: `python3 scripts/check_secrets.py .` passed.
- Limitation: this improves the runtime schema instruction and satisfies a wording assertion; it does not prove that Ollama will select `patch` correctly. The real-image memory update/delete scenario remains pending.
- Test runner leaves ignored artifacts under `engine/` (including `.hermes/` and pytest caches); the direct provenance check rejects those extras. The provenance check was therefore run on a clean detached worktree with only the modified source file overlaid. No ignored artifacts or uncertain persistent volumes were deleted.
