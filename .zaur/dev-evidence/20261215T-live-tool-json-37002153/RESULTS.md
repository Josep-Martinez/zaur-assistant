# Live tool calling and structured JSON — 37002153

- Date: 2026-12-15 15:45 UTC
- Branch: `Fase_1C-Inferencia_local_real`
- Source commit: `370021533928620b3b7c2d99fbac0c33ee3aa557`
- Docker image: `zaur-hermes:validation-37002153`
- Image ID: `sha256:49cd126cd6917cf2a43294f2756241b384f62df36033b329fd89c27af84addd8`
- Platform/size: `linux/arm64`, 1,891,787,268 bytes
- Model: local Ollama `qwen3.5:4b`, digest prefix `7f3251fa6878`, context 4096
- Container: `997617d20def38e75314ba6372df0920fbce0bc7ab19c640d61757c6a68560c`, UID 10001, read-only rootfs, `network=none`, 4 GiB memory limit, 2 CPU limit.
- Data: synthetic tool prompt and fictional JSON title only; dedicated validation project and memory volume. No personal data or accounts.

## Tool call

Started the exact image with the supervisor-only `calculator` test profile and invoked:

`python3 .zaur/runtime-control.py chat --prompt 'Usa la herramienta de cálculo autorizada para sumar 17 y 25. Indica el resultado.' --metrics-json`

ZAUR returned `42`. A read-only query of Hermes `state.db` for the newly created session recorded `tool_call_count=1`, `message_count=4`, and `api_call_count=2`. The message roles were one `user`, two `assistant`, and one `tool`; the single tool row was `zaur_test_add`. This establishes one model request, one allowlisted dispatch, the tool result, and a final model response for this synthetic case. The metrics reported two stream deltas, first text at 5.4279 s, completion at 5.5928 s, model `qwen3.5:4b`, provider `custom`, no fallback, and configured metadata context 4096. These turn-level token totals are not context occupancy.

## Structured JSON

On the same running image, invoked Hermes `agent.auxiliary_client.call_llm(task="title_generation")` against its fixed local bridge endpoint `http://127.0.0.1:11435/v1` with a strict object schema: required string field `title`, length 1–80, no additional properties. Qwen returned JSON that parsed and satisfied those constraints. Sanitized result:

`{"answer_chars":32,"local_endpoint_fixed":true,"model":"qwen3.5:4b","provider":"custom","route_model":"qwen3.5:4b","schema_valid":true,"status":"passed"}`

This validates the bounded Hermes auxiliary route only. It does not establish a general public structured-response API, retry behavior for malformed/truncated model output, or that action execution is gated by this auxiliary route.

## Cancellation observation on this image

The direct client timeout probe on this validation image previously produced `ZAUR inference turn timed out; cancellation acknowledged`; health was immediately healthy and a subsequent ordinary chat returned `OK`. That verifies the direct client's Gateway `prompt.cancel` flow for this timeout case. It does not verify that Ctrl-C in the outer host `docker exec` manager cancels the in-container request. A live Ctrl-C attempt instead returned a partial response, health became temporarily unhealthy, and the gateway finished the generation later (about 114.9 seconds). The host manager signal/TTY propagation remains an open P0 issue; no claim of complete cancellation is made.

## Commands and state

- Runtime start with `--test-tool-profile calculator`: exit 0.
- Real tool chat above: exit 0.
- Hermes session DB count/name query: exit 0; only counts, roles, and tool name were retained here.
- Auxiliary JSON-schema inference: exit 0, `schema_valid=true`.
- Runtime health after tests: healthy.
- The image remains a Docker Desktop/macOS ARM64 experimental validation. This is not Linux production isolation or an AMD64 result.
