# Hermes vendor provenance verification — 37002153

- Date: 2026-12-15
- Branch source: `Fase_1C-Inferencia_local_real`
- Exact source commit: `370021533928620b3b7c2d99fbac0c33ee3aa557`
- Run location: detached worktree `/private/tmp/zaur-live-37002153`; no dirty `engine/` paths were reported by this verifier.
- Command: `python3 scripts/verify_hermes_vendor.py`
- Exit: 0

Verifier result:

```json
{"authorized_local_additions":26,"checkout_eol_normalized_files":44,"commit":"a6d60eda2aa6d0bf59189a79647ca8e35600a141","excluded_upstream_files":975,"result":"PASS","tree":"2ff79868c0292a25e97655bb836fc5d36c1839a8","verified_bytes":246377840,"verified_files":27452,"verified_local_deltas":301,"verified_upstream_files":27426}
```

This confirms the manifest's content/path/mode correspondence against the pinned upstream tree on the inspected snapshot. It does not cryptographically verify upstream authorship/signature or clear component licensing for redistribution.
