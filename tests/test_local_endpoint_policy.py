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
        installer = (ROOT / "scripts" / "native" / "install.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("ZAUR_LLM_BASE_URL=http://127.0.0.1:11434/v1", installer)

    def test_compose_uses_only_the_private_relay(self) -> None:
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("ZAUR_LLM_BASE_URL: http://127.0.0.1:11434/v1", compose)
        self.assertIn("network_mode: service:llm-gateway", compose)
        self.assertIn("network_mode: none", compose)
        self.assertNotIn("ports:", compose)
        self.assertNotIn("${ZAUR_LLM_BASE_URL", compose)

    def test_inference_relay_binds_only_to_loopback(self) -> None:
        relay = (ROOT / "scripts" / "llm_gateway.py").read_text(encoding="utf-8")
        health = (ROOT / "scripts" / "container-health.py").read_text(encoding="utf-8")
        self.assertIn('LISTEN_HOST = "127.0.0.1"', relay)
        self.assertNotIn('LISTEN_HOST = "0.0.0.0"', relay)
        self.assertIn("http://127.0.0.1:11434/health", health)


if __name__ == "__main__":
    unittest.main()
