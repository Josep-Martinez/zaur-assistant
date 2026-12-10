#!/usr/bin/env python3
"""Non-inferencing Ollama and locked ZAUR runtime checks for the macOS CLI."""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
from http.client import HTTPConnection
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, Callable, Mapping, Sequence


OLLAMA_HOST = "127.0.0.1"
OLLAMA_PORT = 11434
REQUIRED_MODEL = "qwen3.5:4b"
MAX_RESPONSE_BYTES = 1_048_576


class RuntimeCheckError(Exception):
    """A safe, user-facing health-check failure."""


@dataclass(frozen=True)
class Listener:
    pid: int
    address: str


def parse_lsof_listeners(output: str) -> list[Listener]:
    """Parse only lsof's TCP LISTEN rows, without surfacing process details."""
    listeners: list[Listener] = []
    for line in output.splitlines():
        fields = line.split()
        if not fields or fields[0] == "COMMAND":
            continue
        if len(fields) < 9 or fields[4] != "IPv4" and fields[4] != "IPv6":
            continue
        if fields[7] != "TCP" or fields[-1] != "(LISTEN)":
            continue
        try:
            pid = int(fields[1])
        except (ValueError, IndexError):
            continue
        listeners.append(Listener(pid=pid, address=fields[-2]))
    return listeners


def validate_loopback_listeners(listeners: Sequence[Listener]) -> None:
    if not listeners:
        raise RuntimeCheckError("no Ollama listener found on TCP 11434")
    allowed = {f"{OLLAMA_HOST}:{OLLAMA_PORT}", f"[::1]:{OLLAMA_PORT}"}
    if any(listener.address not in allowed for listener in listeners):
        raise RuntimeCheckError("Ollama TCP 11434 must listen on loopback only")


def _read_ollama_json(connection: HTTPConnection, path: str) -> Mapping[str, Any]:
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeCheckError(
                f"Ollama returned HTTP {response.status} for {path}"
            )
        payload = response.read(MAX_RESPONSE_BYTES + 1)
    except RuntimeCheckError:
        raise
    except (OSError, TimeoutError) as error:
        raise RuntimeCheckError(
            f"Ollama loopback request failed ({type(error).__name__})"
        ) from None
    if len(payload) > MAX_RESPONSE_BYTES:
        raise RuntimeCheckError("Ollama health response exceeded 1 MiB")
    try:
        value = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        raise RuntimeCheckError(f"Ollama returned invalid JSON for {path}") from None
    if not isinstance(value, dict):
        raise RuntimeCheckError(f"Ollama returned an invalid object for {path}")
    return value


def check_ollama(
    *,
    lsof_path: str | None = None,
    run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    connection_factory: Callable[..., HTTPConnection] = HTTPConnection,
) -> Mapping[str, str]:
    """Check loopback binding, version, and installed model.

    Ollama exposes no public API for reporting its server cloud opt-out. The checker
    therefore does not inspect the server's full process environment; cloud-disabled
    status must come from the controlled server launch and its startup log. This checker
    issues GET requests only and never uses ``ollama pull`` or follows redirects.
    """
    lsof = lsof_path or shutil.which("lsof")
    if not lsof:
        raise RuntimeCheckError("lsof is required to verify Ollama's listener address")
    try:
        result = run(
            [lsof, "-nP", "-iTCP:11434", "-sTCP:LISTEN"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeCheckError(
            f"could not inspect the Ollama listener ({type(error).__name__})"
        ) from None
    listeners = parse_lsof_listeners(result.stdout)
    validate_loopback_listeners(listeners)
    if result.returncode not in (0, 1):
        raise RuntimeCheckError("lsof failed while inspecting the Ollama listener")

    connection = connection_factory(OLLAMA_HOST, OLLAMA_PORT, timeout=3)
    try:
        version = _read_ollama_json(connection, "/api/version")
        tags = _read_ollama_json(connection, "/api/tags")
    finally:
        connection.close()
    server_version = version.get("version")
    models = tags.get("models")
    if not isinstance(server_version, str) or not server_version:
        raise RuntimeCheckError("Ollama version response is missing its version")
    if not isinstance(models, list):
        raise RuntimeCheckError("Ollama tags response is missing its model list")
    if not any(
        isinstance(row, dict) and row.get("name") == REQUIRED_MODEL for row in models
    ):
        raise RuntimeCheckError(
            f"required local model is not installed: {REQUIRED_MODEL}"
        )
    return {
        "version": server_version,
        "model": REQUIRED_MODEL,
        "listeners": ",".join(sorted({row.address for row in listeners})),
        "cloud": "not reported by Ollama API; verify controlled server launch",
    }


async def _probe_gateway(
    client_path: Path, env: Mapping[str, str]
) -> Mapping[str, str]:
    client_directory = str(client_path.parent)
    if client_directory not in sys.path:
        sys.path.insert(0, client_directory)
    try:
        client = importlib.import_module("zaur_live_chat")
    except (ImportError, OSError):
        raise RuntimeCheckError(
            "could not load the pinned ZAUR live chat client"
        ) from None

    try:
        async with client.open_live_session(env=env, timeout_seconds=30) as session:
            # open_live_session verifies the effective locked session fields and tools.show schemas.
            # No prompt is submitted. Hermes may retain an empty session row after the probe.
            return {
                "model": session._expected_model,
                "provider": client.EXPECTED_PROVIDER,
                "fallback": "none",
                "tools": "0",
                "mcp": "0",
                "yolo": "false",
            }
    except client.ZaurChatError as error:
        raise RuntimeCheckError(str(error)) from None


def check_runtime(
    client_path: Path, *, env: Mapping[str, str] | None = None
) -> Mapping[str, str]:
    selected = os.environ if env is None else env
    if selected.get("ZAUR_LIVE_OLLAMA") != "1":
        raise RuntimeCheckError(
            "runtime health requires the explicit ZAUR local-inference gate"
        )
    if selected.get("ZAUR_MODEL_NAME") != REQUIRED_MODEL:
        raise RuntimeCheckError(f"ZAUR_MODEL_NAME must be {REQUIRED_MODEL}")
    if selected.get("ZAUR_LLM_BASE_URL") != "http://127.0.0.1:11434/v1":
        raise RuntimeCheckError(
            "ZAUR_LLM_BASE_URL must use local Ollama on 127.0.0.1:11434"
        )
    result = asyncio.run(_probe_gateway(client_path, selected))
    if result.get("model") != REQUIRED_MODEL:
        raise RuntimeCheckError(
            "effective gateway session selected an unexpected model"
        )
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("ollama")
    runtime = subparsers.add_parser("runtime")
    runtime.add_argument("--client", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "ollama":
            status = check_ollama()
            print(
                "ollama=available "
                f"version={status['version']} model={status['model']} "
                f"listeners={status['listeners']} cloud={status['cloud']}"
            )
        else:
            if (
                not args.client.is_absolute()
                or not args.client.is_file()
                or args.client.is_symlink()
            ):
                raise RuntimeCheckError(
                    "ZAUR live chat client path is not a regular file"
                )
            status = check_runtime(args.client)
            print(
                "gateway=available "
                f"model={status['model']} provider={status['provider']} fallback={status['fallback']} "
                f"tools={status['tools']} mcp={status['mcp']} yolo={status['yolo']}"
            )
    except RuntimeCheckError as error:
        print(f"zaur-health: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
