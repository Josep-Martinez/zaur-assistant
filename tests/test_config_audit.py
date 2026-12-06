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


if __name__ == "__main__":
    unittest.main()
