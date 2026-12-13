# Live cancellation outcome handling

- Date: 2026-12-14 (Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Prior final image before this client patch: `sha256:4da672d088cf75c18e30f56ac81fa2540385d835c9619d9e43d6287d582021cb` (ARM64)
- Model: authorized local `qwen3.5:4b` only; synthetic long-output prompt.

## Finding

A direct in-flight client cancellation sent `prompt.cancel`; the server returned a started receipt first, then the admission settled as `terminal/interrupted`. A subsequent prompt in the same live session returned `OK` and the runtime health probe passed. The client previously reported cancellation unconfirmed because it accepted only `terminal/cancelled`. It now also accepts `terminal/interrupted` as the terminal result of the explicit cancel RPC.

A separate PTY Ctrl-C sent to the host supervisor while it was generating partial text caused the isolated bridge health endpoint to stall; restarting only the temporary ZAUR Compose project restored health and a later prompt succeeded. This hard process-level interruption remains a separate limitation; the controlled RPC cancellation path is the product-level validation target.

## Automated checks

- Live chat tests: see `live-chat-tests.log`.
- Root suite: see `root-suite.log`.
- Ruff and `git diff --check` passed.
- Rebuild and live retest of the client acknowledgement patch are pending.
