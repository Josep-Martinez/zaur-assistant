from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_compose_resources import (
    ResourceCheckError,
    validate_model,
    validate_runtime,
)


def valid_model() -> dict[str, object]:
    return {
        "services": {
            "llm-gateway": {
                "mem_limit": "268435456",
                "pids_limit": 64,
                "cpus": 0.5,
            },
            "hermes": {
                "mem_limit": "4294967296",
                "pids_limit": 256,
                "cpus": 4,
            },
            "backup": {
                "mem_limit": "536870912",
                "pids_limit": 64,
                "cpus": 1,
                "network_mode": "none",
            },
        }
    }


class ComposeResourceCheckTests(unittest.TestCase):
    def test_accepts_finite_limits_for_all_services(self) -> None:
        validate_model(valid_model())

    def test_rejects_missing_limit(self) -> None:
        model = valid_model()
        model["services"]["hermes"]["mem_limit"] = None  # type: ignore[index]
        with self.assertRaisesRegex(ResourceCheckError, "mem_limit"):
            validate_model(model)

    def test_rejects_backup_network_access(self) -> None:
        model = valid_model()
        model["services"]["backup"]["network_mode"] = "bridge"  # type: ignore[index]
        with self.assertRaisesRegex(ResourceCheckError, "network_mode"):
            validate_model(model)

    def test_rejects_runtime_limit_mismatch(self) -> None:
        host_config = {"Memory": 4294967296, "PidsLimit": 256, "NanoCpus": 3000000000}
        with self.assertRaisesRegex(
            ResourceCheckError, "nano_cpus expected 4000000000"
        ):
            validate_runtime("hermes", valid_model(), host_config)

    def test_accepts_runtime_limits_matching_compose(self) -> None:
        host_config = {"Memory": 4294967296, "PidsLimit": 256, "NanoCpus": 4000000000}
        validate_runtime("hermes", valid_model(), host_config)


if __name__ == "__main__":
    unittest.main()
