from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LocalEndpointPolicyTests(unittest.TestCase):
    def test_macos_launcher_uses_fixed_isolated_endpoint_policy(self) -> None:
        launcher = (ROOT / "scripts" / "macos" / "zaur").read_text(encoding="utf-8")
        self.assertNotIn("${ZAUR_LLM_BASE_URL", launcher)
        self.assertIn('"$action"', launcher)
        manager = (ROOT / "scripts" / "macos" / "zaur_isolated_runtime.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('INFERENCE_URL = "http://127.0.0.1:11435/v1"', manager)

    def test_native_linux_defaults_to_loopback_ollama(self) -> None:
        installer = (ROOT / "scripts" / "native" / "install.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("ZAUR_LLM_BASE_URL=http://127.0.0.1:11434/v1", installer)

    def test_native_ollama_service_disables_cloud_features(self) -> None:
        unit = (ROOT / "packaging" / "systemd" / "ollama.service").read_text(
            encoding="utf-8"
        )
        installer = (ROOT / "scripts" / "native" / "install-ollama.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("Environment=OLLAMA_HOST=127.0.0.1:11434", unit)
        self.assertIn("Environment=OLLAMA_NO_CLOUD=1", unit)
        self.assertIn('if [[ "$assignment" == OLLAMA_NO_CLOUD=1 ]]', installer)
        self.assertIn("does not explicitly disable cloud features", installer)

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
        self.assertIn("port = 11435 if isolated else 11434", health)


if __name__ == "__main__":
    unittest.main()
