from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LocalEndpointPolicyTests(unittest.TestCase):
    def test_macos_launcher_overwrites_inherited_remote_endpoint(self) -> None:
        launcher = (ROOT / "scripts" / "macos" / "zaur").read_text(encoding="utf-8")
        self.assertIn('export ZAUR_LLM_BASE_URL="http://127.0.0.1:11434/v1"', launcher)
        self.assertNotIn("${ZAUR_LLM_BASE_URL", launcher)

    def test_native_linux_defaults_to_loopback_ollama(self) -> None:
        installer = (ROOT / "scripts" / "native" / "install.sh").read_text(encoding="utf-8")
        self.assertIn("ZAUR_LLM_BASE_URL=http://127.0.0.1:11434/v1", installer)

    def test_compose_uses_only_the_private_relay(self) -> None:
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("ZAUR_LLM_BASE_URL: http://llm-gateway:11434/v1", compose)
        self.assertNotIn("${ZAUR_LLM_BASE_URL", compose)


if __name__ == "__main__":
    unittest.main()
