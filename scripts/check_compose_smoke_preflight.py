#!/usr/bin/env python3
"""Refuse to run a destructive Compose smoke against existing resources."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable


class SmokePreflightError(ValueError):
    """The generated smoke project is not known to be empty and safe to own."""


VOLUME_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def _read_config(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SmokePreflightError("Compose render is missing or invalid") from exc
    if not isinstance(value, dict):
        raise SmokePreflightError("Compose render must be a JSON object")
    return value


def _existing_names(values: Iterable[str]) -> set[str]:
    return {value.strip() for value in values if value.strip()}


def expected_volume_names(config: dict[str, Any], project_name: str) -> set[str]:
    """Resolve every volume in the rendered Compose model for the smoke project."""
    if config.get("name") != project_name:
        raise SmokePreflightError(
            "rendered Compose project name does not match the smoke project"
        )
    volumes = config.get("volumes")
    if not isinstance(volumes, dict) or not volumes:
        raise SmokePreflightError(
            "rendered Compose model has no named volumes to preflight"
        )

    result: set[str] = set()
    for logical_name, definition in volumes.items():
        if not isinstance(logical_name, str) or not isinstance(definition, dict):
            raise SmokePreflightError(
                "rendered Compose volume declaration is malformed"
            )
        external = definition.get("external", False)
        if external is True or (isinstance(external, dict) and external.get("name")):
            raise SmokePreflightError(
                "smoke Compose volumes must be owned named volumes"
            )
        name = definition.get("name") or f"{project_name}_{logical_name}"
        if not isinstance(name, str) or not VOLUME_NAME_RE.fullmatch(name):
            raise SmokePreflightError("rendered Compose volume name is invalid")
        if name in result:
            raise SmokePreflightError("rendered Compose volume names are not unique")
        result.add(name)
    return result


def check_preflight(
    config: dict[str, Any],
    project_name: str,
    existing_volumes: Iterable[str],
    existing_containers: Iterable[str],
    existing_networks: Iterable[str],
) -> None:
    """Fail closed if any resource this smoke could reuse or remove already exists."""
    expected = expected_volume_names(config, project_name)
    if _existing_names(existing_containers):
        raise SmokePreflightError(
            "containers already exist for the generated smoke project"
        )
    if _existing_names(existing_networks):
        raise SmokePreflightError(
            "networks already exist for the generated smoke project"
        )
    if expected & _existing_names(existing_volumes):
        raise SmokePreflightError(
            "one or more named volumes already exist for the generated smoke project"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--existing-volumes", required=True, type=Path)
    parser.add_argument("--existing-containers", required=True, type=Path)
    parser.add_argument("--existing-networks", required=True, type=Path)
    args = parser.parse_args()
    try:
        config = _read_config(args.config)
        volumes = args.existing_volumes.read_text(encoding="utf-8").splitlines()
        containers = args.existing_containers.read_text(encoding="utf-8").splitlines()
        networks = args.existing_networks.read_text(encoding="utf-8").splitlines()
        check_preflight(config, args.project_name, volumes, containers, networks)
    except (OSError, SmokePreflightError) as exc:
        print(f"Docker smoke preflight refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
