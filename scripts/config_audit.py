#!/usr/bin/env python3
"""Small stdlib-only guard for ZAUR's checked-in Hermes YAML profile."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REQUIRED_DISABLED = {
    "terminal",
    "file",
    "code_execution",
    "delegation",
    "cronjob",
    "computer_use",
    "image_gen",
    "video_gen",
    "catalog",
    "connections",
    "web",
    "search",
    "browser",
    "vision",
    "tts",
    "kanban",
    "desktop_ui",
    "project",
    "video",
    "x_search",
    "discord",
    "discord_admin",
}
DISALLOWED_COMPOSITES = {"coding", "debugging", "safe"}


def audit_config(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    for required in (
        "security_profile: locked-v1",
        'max_output_tokens: "${ZAUR_MODEL_MAX_OUTPUT_TOKENS}"',
        "provider: custom",
        'default: "${ZAUR_MODEL_NAME}"',
        'base_url: "${ZAUR_LLM_BASE_URL}"',
        "reasoning_effort: none",
        "fallback_providers: []",
        "allow_lazy_installs: false",
        "enabled: false",
        "enabled: []",
        "guard_agent_created: true",
    ):
        if required not in text:
            errors.append(f"required config entry is missing: {required}")

    if (
        re.search(r"(?m)^zaur:\n(?:  #[^\n]*\n)*  security_profile: locked-v1$", text)
        is None
    ):
        errors.append("ZAUR security profile must be locked-v1")

    match = re.search(r"(?ms)^  disabled_toolsets:\n((?:^    - [a-z0-9_]+\n)+)", text)
    if not match:
        errors.append("agent.disabled_toolsets list is missing or malformed")
    else:
        configured = {
            line.strip()[2:]
            for line in match.group(1).splitlines()
            if line.strip().startswith("- ")
        }
        missing = REQUIRED_DISABLED - configured
        if missing:
            errors.append("toolsets not disabled: " + ", ".join(sorted(missing)))
        unexpected = configured - REQUIRED_DISABLED
        if unexpected:
            errors.append(
                "unreviewed or unsupported toolsets in the v0.23.6 policy: "
                + ", ".join(sorted(unexpected))
            )
        composites = configured & DISALLOWED_COMPOSITES
        if composites:
            errors.append(
                "configure atomic toolsets explicitly; omit composites: "
                + ", ".join(sorted(composites))
            )
        retained = configured & {"memory", "skills"}
        if retained:
            errors.append(
                "required capabilities must remain available: "
                + ", ".join(sorted(retained))
            )

    if (
        re.search(r"(?ms)^skills:\n(?:  [^\n]+\n)*?  write_approval: true\s*$", text)
        is None
    ):
        errors.append("skill writes must require approval")
    if (
        re.search(r"(?ms)^memory:\n(?:  [^\n]+\n)*?  write_approval: true\s*$", text)
        is None
    ):
        errors.append("memory writes must require approval")
    memory_section = re.search(r"(?ms)^memory:\n(?P<body>(?:[ \t]+[^\n]*\n)*)", text)
    if not memory_section or not re.search(
        r"(?m)^  provider: zaur_sqlite\s*$", memory_section.group("body")
    ):
        errors.append(
            "ZAUR's bundled read-only SQLite memory provider must be selected"
        )
    if re.search(r"(?ms)^plugins:\n  enabled: \[\]\s*$", text) is None:
        errors.append("plugins must start disabled")
    if re.search(r"(?ms)^platform_toolsets:\n  cli: \[\]\s*$", text) is None:
        errors.append("the initial local CLI must have an explicit empty toolset")
    if re.search(r"(?ms)^approvals:\n  mode: manual\s*$", text) is None:
        errors.append("approvals must default to manual")
    if re.search(r"(?m)^mcp_servers: \{\}\s*$", text) is None:
        errors.append("ZAUR must not declare MCP servers in its initial profile")
    if re.search(r"(?m)^(?:hooks|hooks_auto_accept)\s*:", text):
        errors.append(
            "ZAUR must not declare shell hooks, outbound webhooks, or hook auto-approval"
        )
    if re.search(r"(?ms)^webapp:\n  enabled: false\s*$", text) is None:
        errors.append("Hermes Webapp must be explicitly disabled")
    if (
        re.search(
            r"(?ms)^telemetry:\n  shared_metrics:\n    enabled: false\n    send: false\s*$",
            text,
        )
        is None
    ):
        errors.append(
            "ZAUR shared metrics collection and sending must be explicitly disabled"
        )

    if re.search(r"https?://(?!127\.0\.0\.1:11434/)", text):
        errors.append("unexpected network endpoint in Hermes config")
    for forbidden_key in (
        "fallback_model:",
        "openrouter:",
        "anthropic:",
        "gemini:",
        "openai:",
    ):
        if forbidden_key in text.lower():
            errors.append(f"external or legacy provider setting found: {forbidden_key}")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: config_audit.py CONFIG_PATH", file=sys.stderr)
        return 2
    errors = audit_config(Path(argv[1]))
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("Hermes configuration policy checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
