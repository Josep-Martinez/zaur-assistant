# Local gateway owner scope correction

- Date: 2026-12-14 (Europe/Madrid; execution clock 2026-12-13 23:05 UTC)
- Branch: `Fase_1C-Inferencia_local_real`
- Synthetic Compose project: `zaur-f1c-recall-20261213`
- Model: authorized local `qwen3.5:4b` only.

## Finding and correction

Runtime logs identify local gateway agent turns as `platform=cli`. The initial scope fix handled only the `local` enum, leaving the gateway's transient hashed user ID in the owner scope. As a result, SQLite returned the target under the canonical CLI owner scope, while the normal profile searched a different scope. All local transports (`cli`, `local`, `tui`, `desktop`) now clear transient user IDs before opening the explicitly configured, read-only provider. Remote platform IDs remain part of the scope.

## Evidence

- The rebuilt prior image's read-only profile returned the updated synthetic aisle preference and logged one match.
- Direct lookup showed one scoped row and one natural-query match after an approved patch.
- Normal profile before this correction generated an irrelevant answer; this is a failed live generation and is not counted as recall success.
- Focused memory/provider suite and root suite pass; see logs. Rebuild and normal-profile live retest of this correction are pending.
