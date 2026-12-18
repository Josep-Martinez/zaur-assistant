# Synthetic natural memory retrieval evidence

- Date: 2026-12-13 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Base commit before this change: `585b157fc674ffa2db9176b9613f791f2bbe58d1`
- Mode: local unit/integration tests with temporary SQLite databases and synthetic records; no personal data, external embedding service, or additional model.
- Retrieval method: bounded Spanish/English lexical alias expansion over SQLite FTS5. This is lexical retrieval, not semantic search.

## Results

- Baseline diagnostic on the seat/window memory paraphrase set: 2/15 relevant queries returned the target record (13.3%).
- Current in-sample regression: 24/24 queries returned the sole expected record at rank 1 across six synthetic categories (travel preference, diet, meeting, professional contact, task, and permanent project instruction).
- Separate holdout regression: 12/12 paraphrase queries returned the sole expected record at rank 1.
- Unanswered-query checks: 4/4 returned no records.
- Current focused tests: see `memory-and-config-tests.log`.
- Current root suite: 319 passed, 176 subtests passed; see `root-suite.log`.
- Ruff, formatting, config policy audit, secret scan, and `git diff --check`: see their corresponding logs.

## Limits

These are retrieval-only checks. They do not measure model selection, final answer correctness, hallucination, generation variability, latency under Ollama, profile leakage under concurrent live sessions, or end-to-end memory approval/write/update/delete. The larger vocabulary and evaluation are synthetic and small; the held-out paraphrases provide a separate regression set but not a representative population benchmark. Live Qwen/Ollama validation remains outstanding.
