# Confirm asynchronous cancellation settlement

- Date: 2026-12-14 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Pre-patch runtime image: `sha256:4da672d088cf75c18e30f56ac81fa2540385d835c9619d9e43d6287d582021cb` (ARM64)
- Model: authorized local `qwen3.5:4b` only; synthetic long output.

## Finding and change

Live `prompt.cancel` returned a `started` receipt immediately; a later `prompt.receipt` became `terminal/interrupted`. The client now polls the durable receipt for up to five seconds after an accepted queued/started cancellation and reports success only after a terminal cancelled/interrupted result. The RPC and receipt polling remain bounded. The cancelled-task path gets ten seconds to complete that bounded confirmation.

A live direct async cancellation on the prior image proved the receipt transitioned to terminal/interrupted, a subsequent prompt on the same session returned `OK`, and health stayed good. This commit adds the confirmation logic. A rebuilt-image live retest is pending.

## Automated checks

- Live chat tests: 47 passed, 37 subtests passed.
- Root suite: 321 passed, 176 subtests passed.
- Ruff, focused formatting, and whitespace checks passed.
