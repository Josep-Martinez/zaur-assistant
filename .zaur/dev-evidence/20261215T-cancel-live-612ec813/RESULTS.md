# Live cancellation validation — 612ec813

- Date: 2026-12-15
- Branch: `Fase_1C-Inferencia_local_real`
- Host controller source commit: `612ec813` (`fix: cancel isolated chat process by nonce`)
- Engine image: `zaur-hermes:validation-37002153`, ID `sha256:49cd126cd6917cf2a43294f2756241b384f62df36033b329fd89c27af84addd8`, `linux/arm64`, 1,891,787,268 bytes.
- Model: local Ollama `qwen3.5:4b`, digest prefix `7f3251fa6878`, context 4096.
- Data: synthetic fictional story prompt only. No account or personal data.
- The isolated validation worktree selected its dedicated project/image by changing only the constants `PROJECT_NAME` and `ISOLATED_IMAGE`; the cancellation implementation was copied from the committed host controller. The container remained UID 10001, rootfs read-only, network none, with bounded memory/CPU.

## Live cancellation path

1. Restarted the same image with test profiles disabled; runtime start and health returned exit 0.
2. Started a synthetic long Spanish story request through the host manager. Streaming text appeared before completion.
3. Sent Ctrl-C while generation was still producing output. The manager printed `Chat de ZAUR cancelado.`; the per-request random nonce let a fixed guest helper identify only the matching `/opt/zaur/scripts/zaur_live_chat.py` process and deliver SIGINT using `pidfd_send_signal`.
4. Runtime health returned healthy (exit 0).
5. A new synthetic chat returned `OK`.
6. A read-only `/proc` check counted `active_chat_processes=0`.

The full generated story and partial response were not retained. If the helper cannot prove that the nonce-matched process exited, the host reports cancellation as unconfirmed rather than claiming success. No container-wide signal or broad process match is used.

## Current local checks

- Root suite: `engine/.venv/bin/python -m pytest -q tests` — exit 0, **331 passed, 180 subtests**, 26.44 s; `root-suite.log`.
- Focused manager/bridge suite: `engine/.venv/bin/python -m pytest -q tests/test_zaur_isolated_runtime.py tests/test_stdio_ollama_bridge.py` — exit 0, **119 passed, 114 subtests**; `focused-suite.log`.
- Ruff check — exit 0; `ruff.log`.
- Ruff format check — exit 0; `ruff-format.log`.
- Secret scan — exit 0; `secrets.log`.
- `git diff --check` — exit 0.

This validates cancellation on Docker Desktop's Linux/ARM64 guest using Ollama local. It does not validate native macOS or the target Linux production runtime, nor the complete disconnect/concurrency/backpressure/failure matrix.
