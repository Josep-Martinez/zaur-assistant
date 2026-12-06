#!/usr/bin/env python3
"""Check finite Compose resource limits and their Docker runtime values."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


REQUIRED_SERVICES = {"llm-gateway", "hermes", "backup"}
NANO_CPUS = Decimal(1_000_000_000)


class ResourceCheckError(ValueError):
    """Raised when a Compose model or runtime omits an enforced limit."""


def _positive_int(value: Any, field: str, service: str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ResourceCheckError(f"{service} has invalid {field}: {value!r}") from exc
    if parsed <= 0:
        raise ResourceCheckError(f"{service} has no positive {field} limit")
    return parsed


def _expected_limits(service: str, model: dict[str, Any]) -> dict[str, int]:
    try:
        config = model["services"][service]
        memory = _positive_int(config.get("mem_limit"), "mem_limit", service)
        pids = _positive_int(config.get("pids_limit"), "pids_limit", service)
        cpus = Decimal(str(config.get("cpus")))
    except (KeyError, InvalidOperation) as exc:
        raise ResourceCheckError(
            f"Compose model has invalid resources for {service}"
        ) from exc
    if cpus <= 0:
        raise ResourceCheckError(f"{service} has no positive cpus limit")
    return {
        "memory": memory,
        "pids": pids,
        "nano_cpus": int(cpus * NANO_CPUS),
    }


def validate_model(model: dict[str, Any]) -> None:
    services = model.get("services")
    if not isinstance(services, dict):
        raise ResourceCheckError("Compose config has no services object")
    missing = REQUIRED_SERVICES - services.keys()
    if missing:
        raise ResourceCheckError(
            "Compose config is missing services: " + ", ".join(sorted(missing))
        )
    for service in sorted(REQUIRED_SERVICES):
        _expected_limits(service, model)
    if services["backup"].get("network_mode") != "none":
        raise ResourceCheckError("backup must have network_mode: none")


def validate_runtime(
    service: str, model: dict[str, Any], host_config: dict[str, Any]
) -> None:
    expected = _expected_limits(service, model)
    actual = {
        "memory": _positive_int(host_config.get("Memory"), "runtime memory", service),
        "pids": _positive_int(host_config.get("PidsLimit"), "runtime PIDs", service),
        "nano_cpus": _positive_int(host_config.get("NanoCpus"), "runtime CPU", service),
    }
    differences = [
        f"{name} expected {value}, got {actual[name]}"
        for name, value in expected.items()
        if actual[name] != value
    ]
    if differences:
        raise ResourceCheckError(
            f"{service} runtime resource mismatch: " + "; ".join(differences)
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", required=True, type=Path, help="docker compose config --format json"
    )
    parser.add_argument("--service", choices=sorted(REQUIRED_SERVICES))
    parser.add_argument("--runtime-host-config", action="store_true")
    args = parser.parse_args()
    if args.runtime_host_config and not args.service:
        parser.error("--runtime-host-config requires --service")
    try:
        model = json.loads(args.config.read_text(encoding="utf-8"))
        validate_model(model)
        if args.runtime_host_config:
            host_config = json.load(sys.stdin)
            validate_runtime(args.service, model, host_config)
            print(f"{args.service}: runtime memory, CPU, and PID limits match Compose.")
        else:
            print(
                "Compose model: all services have finite memory, CPU, and PID limits."
            )
    except (OSError, json.JSONDecodeError, ResourceCheckError) as exc:
        print(f"Compose resource check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
