# Locked local memory scope integration fix

- Date: 2026-12-13 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Synthetic runtime project: `zaur-f1c-recall-20261213`
- Model: authorized local `qwen3.5:4b`; no other model or service used.

## Finding

The approved synthetic memory existed in the SQLite database and direct provider lookup returned the expected single record. The live gateway turns did not retrieve it. Inspection of effective gateway construction found that locked local sessions set `skip_memory=True` via `ignore_rules`; this also suppressed the explicitly configured ZAUR read-only SQLite provider. The operator memory test profile also inherited a per-session `user_id`, while its approval mirror used the canonical local profile scope.

The fix confines an exception to the explicitly configured bundled provider on primary local-owner turns. It is read-only and exposes zero tool schemas. Local gateway and CLI resolve to one canonical owner scope, and transient user IDs are removed for the local test profile. Subagents, safe workers, and remote platform identity boundaries retain their existing gates.

## Validation

- Focused memory/provider tests: 37 passed; see `focused-tests.log`.
- Root suite: 319 passed, 176 subtests passed; see `root-suite.log`.
- Ruff and whitespace checks passed; see logs.
- An earlier live run on the prior image failed retrieval despite a direct SQLite hit; no generated answers are used as positive evidence. Rebuild and live retest of this fix are pending.
