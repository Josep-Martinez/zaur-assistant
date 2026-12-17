# minimatch release-age verification

- Checked: 2026-12-17 (Europe/Madrid).
- Branch: `Fase_1C-Inferencia_local_real`; code source at `9b39b106`.
- Read-only project policy: `engine/pnpm-workspace.yaml` sets `minimumReleaseAge: 20160` minutes (14 days).
- Command: `npm view minimatch@11.0.12 time --json` (registry metadata only; no package installed and no lockfile changed).
- Official npm registry result: `11.0.12` published `2026-12-08T18:07:54.116Z`; 14-day release-age eligibility is `2026-12-22T18:07:54.116Z`. The current date precedes that deadline, so the quarantine has not expired.
- Related registry metadata: `11.0.13` published `2026-12-12T22:12:50.942Z`; this remains in quarantine until `2026-12-26T22:12:50.942Z` under the same policy.
- No version was upgraded and the age policy was not changed or bypassed. Recheck after the eligibility time before deciding whether an upgrade is compatible and appropriate.
