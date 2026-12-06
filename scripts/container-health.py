#!/usr/bin/env python3
"""Health probes for the isolated inference proxy and Hermes gateway."""

from __future__ import annotations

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


def gateway_is_healthy(url: str = "http://127.0.0.1:11434/health") -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=2) as response:
            return response.status == 200 and response.read(128).startswith(
                b'{"status":"ok"'
            )
    except (OSError, urllib.error.URLError, TimeoutError):
        return False


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {"gateway", "hermes"}:
        print("usage: container-health.py gateway|hermes", file=sys.stderr)
        return 2
    if argv[1] == "gateway":
        healthy = gateway_is_healthy("http://127.0.0.1:11434/health")
    else:
        healthy = has_hermes_gateway() and gateway_is_healthy()
    if not healthy:
        print(f"{argv[1]} health check failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
