from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader(
    "container_health", str(ROOT / "scripts" / "container-health.py")
)
spec = importlib.util.spec_from_loader(loader.name, loader)
assert spec is not None
health = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = health
loader.exec_module(health)


class Response:
    status = 200

    def __init__(self, value: bytes):
        self.value = value

    def __enter__(self) -> Response:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self, _limit: int) -> bytes:
        return self.value


class IsolatedHealthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = mock.patch.dict(
            "os.environ",
            {
                "ZAUR_INFERENCE_PROFILE": "macos-isolated-docker",
                "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11435/v1",
                "ZAUR_MODEL_NAME": "qwen3.5:4b",
            },
            clear=True,
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_isolated_probe_uses_fixed_relay_endpoint_and_checks_model(self) -> None:
        opener = mock.MagicMock()
        opener.open.return_value = Response(b'{"status":"ok","model":"qwen3.5:4b"}')
        with mock.patch.object(
            health.urllib.request, "build_opener", return_value=opener
        ):
            self.assertTrue(health.gateway_is_healthy(isolated=True))
        opener.open.assert_called_once_with("http://127.0.0.1:11435/health", timeout=2)

    def test_isolated_probe_rejects_profile_mismatch_before_network(self) -> None:
        import os

        os.environ["ZAUR_INFERENCE_PROFILE"] = "ordinary"
        with mock.patch.object(health.urllib.request, "build_opener") as build_opener:
            self.assertFalse(health.gateway_is_healthy(isolated=True))
        build_opener.assert_not_called()

    def test_isolated_probe_rejects_wrong_response_model(self) -> None:
        opener = mock.MagicMock()
        opener.open.return_value = Response(b'{"status":"ok","model":"other:1b"}')
        with mock.patch.object(
            health.urllib.request, "build_opener", return_value=opener
        ):
            self.assertFalse(health.gateway_is_healthy(isolated=True))

    def test_unknown_health_mode_is_rejected(self) -> None:
        with mock.patch.object(health, "gateway_is_healthy") as probe:
            self.assertEqual(health.main(["container-health.py", "anything"]), 2)
        probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
