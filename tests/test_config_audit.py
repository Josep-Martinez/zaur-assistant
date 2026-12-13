from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from config_audit import audit_config

CONFIG = Path(__file__).resolve().parents[1] / "config" / "hermes.yaml"


class ConfigAuditTests(unittest.TestCase):
    def test_project_profile_passes_and_keeps_skills_available(self) -> None:
        self.assertEqual(audit_config(CONFIG), [])
        text = CONFIG.read_text(encoding="utf-8")
        self.assertNotIn("    - skills\n", text)
        self.assertNotIn("    - memory\n", text)
        self.assertIn("  write_approval: true\n\nmemory:\n", text)
        self.assertIn("memory:\n  write_approval: true\n", text)

    def test_remote_provider_and_fallback_are_rejected(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(
                original.replace(
                    "fallback_providers: []", "fallback_providers: [openai]"
                )
                + "\n# https://api.openai.com/v1\n"
            )
            errors = audit_config(altered)
        self.assertTrue(any("fallback_providers" in error for error in errors))
        self.assertTrue(any("unexpected network endpoint" in error for error in errors))

    def test_local_qwen_openai_compatibility_disables_default_thinking(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace("  reasoning_effort: none\n", "")
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("reasoning_effort: none" in error for error in errors))

    def test_zaur_locked_security_profile_is_required(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        for altered_text in (
            original.replace(
                "security_profile: locked-v1\n", "security_profile: off\n"
            ),
            original.replace("  security_profile: locked-v1\n", ""),
        ):
            with self.subTest(altered=altered_text[:80]):
                with tempfile.TemporaryDirectory() as directory:
                    altered = Path(directory) / "config.yaml"
                    altered.write_text(altered_text)
                    errors = audit_config(altered)
                self.assertTrue(any("security profile" in error for error in errors))

    def test_missing_disabled_capability_is_rejected(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace("    - terminal\n", "")
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("terminal" in error for error in errors))

    def test_composite_toolset_is_rejected(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "    - project\n", "    - project\n    - coding\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("omit composites" in error for error in errors))

    def test_unreviewed_or_unknown_toolset_is_rejected(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "    - discord_admin\n", "    - discord_admin\n    - messaging\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(
            any("unreviewed or unsupported toolsets" in error for error in errors)
        )

    def test_memory_or_skill_write_approval_is_required(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "memory:\n  write_approval: true\n", "memory:\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("memory writes" in error for error in errors))

    def test_locked_profile_requires_sqlite_provider_under_memory_section(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered = original.replace(
            "  provider: zaur_sqlite\n",
            "\n# This unrelated key must not satisfy the memory provider policy.\n"
            "other:\n  provider: zaur_sqlite\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.yaml"
            config.write_text(altered)
            errors = audit_config(config)
        self.assertTrue(any("SQLite memory provider" in error for error in errors))

    def test_mcp_server_declaration_is_rejected(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "mcp_servers: {}", "mcp_servers:\n  unexpected:\n    command: mcp-server"
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(
            any("must not declare MCP servers" in error for error in errors)
        )

    def test_shell_hooks_outbound_webhooks_and_auto_accept_are_rejected(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        for extra in (
            "hooks:\n  on_session_start:\n    - command: /tmp/hook.sh\n",
            "hooks:\n  outbound:\n    - url: https://example.invalid/hook\n      events: [on_session_end]\n",
            "hooks_auto_accept: true\n",
        ):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as directory:
                altered = Path(directory) / "config.yaml"
                altered.write_text(original + "\n" + extra)
                errors = audit_config(altered)
            self.assertTrue(any("shell hooks" in error for error in errors))

    def test_shared_metrics_must_be_explicitly_disabled(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "telemetry:\n  shared_metrics:\n    enabled: false\n    send: false\n",
            "telemetry:\n  shared_metrics:\n    enabled: true\n    send: true\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("shared metrics" in error for error in errors))

    def test_local_cli_toolsets_must_start_empty(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "platform_toolsets:\n  cli: []", "platform_toolsets:\n  cli: [terminal]"
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("empty toolset" in error for error in errors))

    def test_approvals_must_start_manual(self) -> None:
        original = CONFIG.read_text(encoding="utf-8")
        altered_text = original.replace(
            "approvals:\n  mode: manual", "approvals:\n  mode: off"
        )
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "config.yaml"
            altered.write_text(altered_text)
            errors = audit_config(altered)
        self.assertTrue(any("manual" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
