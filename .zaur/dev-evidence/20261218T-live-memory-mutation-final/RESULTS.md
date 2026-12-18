# Live ZAUR memory mutation and runtime check

- Date: 2026-12-18 (UTC execution; local timezone Europe/Madrid)
- Branch: `Fase_1C-Inferencia_local_real`
- Repository HEAD: `e19b0d173cd6a3f842d3f32e2fb0c6200e0360a4`
- Engine behavior: commit `127cf57a` (`fix: route explicit seat memory mutations through approval`)
- Temporary isolated project: `zaur-macos-isolated-live-20261218`
- Image: `zaur-hermes:dev`, `sha256:9e705baf7d1795e09880f6ec856cf358d5fca6df18589da916ecb1ad7f585465`, Linux ARM64
- Model: `qwen3.5:4b`, authorized digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`
- Data: synthetic seat preference only; temporary isolated Docker volume, removed after the run

## Isolation and model

The temporary runtime passed its built-in preflight and health checks. Direct container inspection reported UID/GID `10001:10001`, `network_mode=none`, read-only root filesystem, and `cap_drop=ALL`. Ollama remained on host loopback and the host broker used the fixed `docker exec` stdio protocol. `ollama ps` showed context `4096`; the model was stopped after testing and retained on disk.

## Live memory cycle

- Natural add produced one pending proposal; preview showed target `user` and the synthetic window-seat fact. Approval with its displayed digest succeeded.
- Natural request to change the preference to aisle produced a `patch` with the exact existing entry and replacement. Approval with the displayed digest succeeded.
- A paraphrased question about which seat to choose returned the updated aisle preference.
- A natural remove proposal was rejected; a subsequent question still returned the preference.
- A second remove proposal was refused with a deliberately incorrect digest and remained pending. Approval with the exact preview digest succeeded.
- A later attempt to reuse the already consumed approval was refused.
- A paraphrased question after removal abstained. Read-only SQLite checks reported 0 active memory rows, 0 FTS5 matches for seat terms, and 0 pending memory approvals.
- After stopping and restarting ZAUR on the same temporary volume, health passed, pending approvals remained 0, and a new question still abstained.

This validates one narrow synthetic preference path end to end. It does not establish general memory recall accuracy, contradictory-fact resolution, cross-scope isolation, or the ≥90% representative acceptance target.

## Tool call, streaming, cancellation, and latency sample

- In the explicitly enabled calculator test profile, Ollama called `zaur_test_add` once and returned `42`; the synthetic session database recorded one result for that tool.
- One warm tool-call turn reported first visible text at 3.9419 s and completion at 4.5322 s. A separate warm `OK` turn reported first text at 0.1294 s and completion at 0.2311 s. These are individual samples on Apple M5/Docker Desktop, not a benchmark distribution.
- `zaur_live_chat.py` emitted an assistant text delta before cancellation. The exact host chat process received SIGINT, exited 130 with the interruption marker, then the isolated health check passed and a subsequent `OK` request completed.
- Metrics reported `context_length=4096`; Ollama `ps` showed context 4096. `input_tokens_delta` is a session-usage delta and may aggregate multiple model/tool rounds; it is not a per-request token count. Effective context occupancy per request remains unmeasured.

## Compose Ollama path diagnostic

The ordinary `compose.ollama.yaml` path failed its gateway health check. Adding only an explicit `host-gateway` mapping in a temporary uncommitted attempt resolved the hostname but the internal-only network had no route to the host. That temporary change was reverted. No external network was enabled. The successful live validation used the existing isolated stdio broker architecture instead.

## Commands and outcomes

- Focused memory tests on engine snapshot: 36 passed; Ruff, secret scan, `git diff --check`, and clean-snapshot Hermes provenance verification passed.
- Temporary isolated image build: exit 0.
- Temporary isolated runtime start/health: pass.
- Natural memory add/patch/remove with native review: pass as described above.
- Tool call and live cancellation with post-cancel recovery: pass as described above.
- Temporary runtime container and its volume were removed. The prior volume `zaur-macos-isolated_hermes_data` was not mounted or modified. The failed ordinary Compose attempt was stopped and its network/container removed; existing `zaur_zaur_data` and `zaur_zaur_config` volumes are labeled from 2026-12-08, predate this execution, and were left untouched. Ollama app quit via AppleScript returned a cancellation error. Exact-process termination and GUI-domain bootout were followed by automatic relaunches. Finally, the exact RunningBoard app label `gui/501/application.com.electron.ollama.57527747.57527757` was temporarily disabled with `launchctl disable`, then terminated. Two checks showed no Ollama app/serve process, no loaded model, and no listener on 11434/11435. Restore by running `launchctl enable gui/501/application.com.electron.ollama.57527747.57527757 && open -a Ollama`. This is a reversible per-user launchd override; no startup files were edited. Docker Desktop remains open because its daemon is shared and another active container was present before ZAUR work. No ZAUR containers remain, and the uniquely named temporary live volume was removed. All older/uncertain ZAUR volumes were preserved.

The general JSON Schema API, full failure matrix, multiple-scope live isolation, and representative recall evaluation were not tested in this run.
