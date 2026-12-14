# Live ZAUR memory lifecycle — 14 Dec 2026

- Branch: `Fase_1C-Inferencia_local_real`
- Source revision: `cd1fd7eb` (20 local commits ahead of origin branch `585b157f` at test start)
- Platform: macOS 27.2.1 / Apple M5, Docker Desktop Linux ARM64; synthetic state volume only
- Image: `sha256:3359b0bfa3ad79a1aa8c34af3452f23c9fa31d73d26928d2e1c03b8c869d2006`
- Model: local Ollama `qwen3.5:4b`, expected digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`, configured context 4096
- Runtime controls observed: UID 10001, read-only rootfs, `network=none`, all capabilities dropped, 128 PID limit, 4 GiB memory, 2 CPU, one newly named temporary Hermes volume.

## Results

1. A Spanish natural-language request proposed the synthetic profile preference “prefers the window seat while travelling”. The operator inspected the exact pending content and digest and approved it.
2. A new session retrieved the preference for a paraphrased travel-seat question. The model added unsupported seat-code advice.
3. After a container restart with the same synthetic volume, a new session still mentioned the preference. Other natural paraphrases were inconsistent: one response said it had no preference recorded and invented “6A”. Direct SQLite retrieval and provider prefetch each matched the stored fact for the tested paraphrases; a mismatched identity scope returned no match.
4. A natural correction to change window to aisle proposed an `add` in the `memory` target, not a `patch` of the existing `user` record. A second, explicit correction prompt did the same. Both pending additions were rejected; no contradictory fact was written.
5. A natural-language forget request first ended in a transient gateway failure without a pending operation. One fresh retry proposed `remove` of the exact window-seat record from `user` profile. The reviewed digest was approved; pending approvals then equalled zero.
6. A fresh natural-language question after deletion received a fabricated seat preference. Read-only SQLite verification showed zero active matching rows, zero matching FTS5 rows, zero active `user` profile rows, and zero pending approved mutations.

## Assessment

Creation, digest-bound approval, persistence across restart, approved deletion, FTS5 cleanup, and absence of pending mutations passed live on this image. Natural-language update routing failed twice; generation both ignored a retrieved fact and hallucinated facts, including after deletion. Retrieval and generation failures are therefore separated: lexical retrieval/provider scope matched the known fact; the remaining P0 is model grounding/abstention and safe natural correction routing. This does **not** meet the ≥90% natural recall target and does not close Phase 1C.

Other live raw logs are stored beside this file; this summary intentionally omits session keys, conversation bodies beyond the synthetic fact, and opaque request hashes.
