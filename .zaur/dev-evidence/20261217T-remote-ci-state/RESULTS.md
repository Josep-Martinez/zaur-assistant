# GitHub Actions state check

- Checked: 2026-12-17 (read-only GitHub API).
- Repository: `Josep-Martinez/zaur-assistant`.
- Branch head returned by GitHub: `585b157fc674ffa2db9176b9613f791f2bbe58d1`.
- Local branch at check: `Fase_1C-Inferencia_local_real`, HEAD `35d7ed39`; 85 local commits ahead. No push performed.
- Latest workflow run: [ZAUR CI/CD #49171317444](https://github.com/Josep-Martinez/zaur-assistant/actions/runs/49171317444), commit `585b157f`, created 2026-12-13, conclusion `failure`.
- Job results: containers linux/amd64 PASS; containers linux/arm64 PASS; Policy and scripts PASS; Native tests macOS ARM64 PASS; Dependencies and licenses FAIL; Native tests Linux AMD64 CANCELLED.
- Dependency job failure steps: OSV scan and license inventory. Log tail reported 757 `UNKNOWN` license occurrences; this count is not a unique component count.
- Linux job log recorded four test failures before cancellation at 38.1% after ~47 minutes: `tests/agent/test_memory_provider_caller_profile.py::test_agent_whose_provider_instance_is_refused_is_told_and_runs_without_it`; `tests/approval/test_approval_detection_backtracking.py::test_blank_line_heredoc_finishes_end_to_end`; and two parametrizations of `tests/approval/test_approval_windows.py::...::test_repeated_launcher_words_scan_in_linear_time`. It later timed out/cancelled while progressing through cron tests. These results belong to the remote commit, not the current local source.
- The current `docs/testing-and-ci.md` already includes diagnosis of the remote run and explicitly leaves Linux/hosted CI unresolved. This evidence preserves the independent live state check; it does not turn the remote run green.
