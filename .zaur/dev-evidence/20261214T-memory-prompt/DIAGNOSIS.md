# Recall context instruction update

- Date: 2026-12-14 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Prior image: ARM64 isolated image built from `df0e3666acec59a542e95abc35bbc7cb89de464b` and its committed engine tree.
- Model: authorized local `qwen3.5:4b` only; synthetic owner memory.

## Live baseline

The ordinary local profile retrieved a synthetic aisle preference across paraphrases. In the 6-query held-out live generation sample, 5 answers were correct and one answer ignored the retrieved fact while inventing an unrelated seat-location detail. No-answer query about a car returned an unsupported categorical answer once in the earlier sample; the later sample answered it as a fact about the assistant. These are generation failures, even though FTS retrieval was correct.

The compact prefetch now explicitly directs the model to use a relevant profile fact as evidence and say it does not remember when no applicable fact exists. Stored content remains untrusted data and cannot grant permissions or change policy; embedded instructions are explicitly ignored.

## Automated checks

- Focused memory/provider tests: 37 passed.
- Root suite: 321 passed, 176 subtests passed.
- Ruff and whitespace checks passed.
- Live retest of the new wording is pending.
