#!/usr/bin/env python3
"""Health probes for the isolated inference proxy and Hermes gateway."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def has_hermes_gateway(proc_root: Path = Path("/proc")) -> bool:
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            command = (
                (entry / "cmdline")
                .read_bytes()
                .replace(b"\0", b" ")
                .decode("utf-8", errors="ignore")
                .lower()
            )
        except (OSError, PermissionError):
            continue
        if "hermes" in command and "gateway" in command:
            return True
    return False


def _isolated_profile_enabled() -> bool:
    return (
        os.environ.get("ZAUR_INFERENCE_PROFILE") == "macos-isolated-docker"
        and os.environ.get("ZAUR_LLM_BASE_URL") == "http://127.0.0.1:11435/v1"
        and bool(os.environ.get("ZAUR_MODEL_NAME"))
    )


def gateway_is_healthy(*, isolated: bool = False) -> bool:
    if isolated and not _isolated_profile_enabled():
        return False
    port = 11435 if isolated else 11434
    url = f"http://127.0.0.1:{port}/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=2) as response:
            if response.status != 200:
                return False
            body = response.read(1024)
            payload = json.loads(body)
            if not isinstance(payload, dict) or payload.get("status") != "ok":
                return False
            return not isolated or payload.get("model") == os.environ.get(
                "ZAUR_MODEL_NAME"
            )
    except (OSError, urllib.error.URLError, TimeoutError, ValueError):
        return False


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {
        "gateway",
        "hermes",
        "gateway-isolated",
        "hermes-isolated",
    }:
        print(
            "usage: container-health.py gateway|hermes|gateway-isolated|hermes-isolated",
            file=sys.stderr,
        )
        return 2
    if argv[1] == "gateway":
        healthy = gateway_is_healthy()
    elif argv[1] == "gateway-isolated":
        healthy = gateway_is_healthy(isolated=True)
    elif argv[1] == "hermes-isolated":
        healthy = has_hermes_gateway() and gateway_is_healthy(isolated=True)
    else:
        healthy = has_hermes_gateway() and gateway_is_healthy()
    if not healthy:
        print(f"{argv[1]} health check failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
