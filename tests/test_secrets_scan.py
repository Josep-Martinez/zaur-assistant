from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_secrets import forbidden_file, is_vendor_fixture, scan_text


class SecretScannerTests(unittest.TestCase):
    def test_detects_common_token_and_private_key_shapes(self) -> None:
        token = "gh" + "p_" + ("A" * 36)
        private_key = "-----BEGIN " + "PRIVATE KEY-----"
        self.assertTrue(scan_text(token))
        self.assertTrue(scan_text(private_key))

    def test_does_not_flag_example_placeholders(self) -> None:
        sample = "ZAUR_MODEL_NAME=zaur-infra-test\nPASSWORD=replace-me"
        self.assertFalse(scan_text(sample))

    def test_secret_file_names_are_rejected_except_example_env(self) -> None:
        self.assertTrue(forbidden_file(Path(".env")))
        self.assertTrue(forbidden_file(Path("token.age")))
        self.assertFalse(forbidden_file(Path(".env.example")))

    def test_upstream_test_fixtures_are_distinguished_from_runtime_source(self) -> None:
        root = Path("/workspace/zaur")
        self.assertTrue(
            is_vendor_fixture(root / "engine/tests/hermes_cli/test_auth.py", root)
        )
        self.assertTrue(is_vendor_fixture(root / "engine/.env.example", root))
        self.assertFalse(is_vendor_fixture(root / "engine/agent/client.py", root))


if __name__ == "__main__":
    unittest.main()
