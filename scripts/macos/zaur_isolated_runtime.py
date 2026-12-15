#!/usr/bin/env python3
"""Fail-closed lifecycle manager for ZAUR's experimental isolated Docker runtime.

This module targets the project-owned ``hermes`` Compose service only. The service
must be an idle container with ``network_mode: none``; this host-side manager starts
the stdio inference broker and invokes fixed Hermes/health/chat commands with
``docker exec``. It never gives the container a Docker socket or host path.

The runtime is experimental and for synthetic development data only. It is not a
Linux production installer or a substitute for the Phase 2 host validation.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import math
import os
from pathlib import Path
import pwd
import re
import shlex
import shutil
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Generator, Mapping, Sequence
from urllib.parse import urlsplit


MODEL_NAME = "qwen3.5:4b"
MODEL_CONTEXT_TOKENS = 4096
MODEL_MAX_OUTPUT_TOKENS = 768
INFERENCE_PROFILE = "macos-isolated-docker"
INFERENCE_URL = "http://127.0.0.1:11435/v1"
SERVICE_NAME = "hermes"
PROJECT_NAME = "zaur-macos-isolated"
ISOLATED_COMPOSE_FILE = "compose.macos-isolated.yaml"
ISOLATED_IMAGE = "zaur-hermes:dev"
EXPECTED_TMPFS_BYTES = {"/tmp": 64 * 1024**2, "/run": 8 * 1024**2}
MAX_CONTAINER_PIDS = 128
MAX_CONTAINER_MEMORY_BYTES = 4 * 1024**3
MAX_CONTAINER_NANO_CPUS = 2_000_000_000
GATEWAY_SUPERVISOR_SCRIPT = "/opt/zaur/scripts/macos/isolated_gateway_supervisor.py"
CONTAINER_ENTRYPOINT = "/opt/zaur/scripts/container-entrypoint.sh"
HEALTH_SCRIPT = "/opt/zaur/scripts/container-health.py"
LIVE_CHAT_SCRIPT = "/opt/zaur/scripts/zaur_live_chat.py"
CHAT_CANCEL_NONCE_ENV = "ZAUR_CHAT_NONCE"
CHAT_CANCEL_HELPER = r"""
import os, signal, sys, time
nonce = os.environ.get("ZAUR_CHAT_NONCE", "")
if len(nonce) < 40:
    raise SystemExit(2)
needle = ("ZAUR_CHAT_NONCE=" + nonce).encode()
expected = b"/opt/zaur/scripts/zaur_live_chat.py"
separator = bytes([0])
def matches(pid):
    base = "/proc/" + str(pid)
    try:
        argv = open(base + "/cmdline", "rb").read().split(separator)
        env = open(base + "/environ", "rb").read().split(separator)
    except OSError:
        return False
    return len(argv) > 1 and argv[1] == expected and needle in env
found = [int(value) for value in os.listdir("/proc") if value.isdecimal() and matches(int(value))]
if not found:
    raise SystemExit(5)
if len(found) != 1:
    raise SystemExit(3)
pid = found[0]
try:
    pidfd = os.pidfd_open(pid)
except ProcessLookupError:
    raise SystemExit(5)
try:
    if not matches(pid):
        raise SystemExit(5)
    signal.pidfd_send_signal(pidfd, signal.SIGINT)
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        if not matches(pid):
            raise SystemExit(0)
        time.sleep(0.05)
    raise SystemExit(4)
finally:
    os.close(pidfd)
"""
MEMORY_ADMIN_SCRIPT = "/opt/zaur/scripts/zaur_memory_admin.py"
HERMES_COMMAND = "/home/zaur/.local/bin/hermes"
HERMES_HOME = "/var/lib/zaur/hermes"
CONTAINER_UID = "10001:10001"
CONTAINER_IMAGE_ENV = {
    "PATH": "/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONUNBUFFERED": "1",
}
COMMAND_TIMEOUT_SECONDS = 20.0
BUILD_TIMEOUT_SECONDS = 1800.0
MAX_BUILD_LOG_BYTES = 32 * 1024 * 1024
START_TIMEOUT_SECONDS = 60.0
STOP_TIMEOUT_SECONDS = 10.0
POLL_INTERVAL_SECONDS = 0.2
CHAT_TIMEOUT_SECONDS = 1800.0
MEMORY_ADMIN_TIMEOUT_SECONDS = 15.0
TEST_TOOL_PROFILE_ENV = "ZAUR_TEST_TOOL_PROFILE"
TEST_TOOL_PROFILE = "calculator"
TEST_MEMORY_PROFILE_ENV = "ZAUR_TEST_MEMORY_PROFILE"
TEST_MEMORY_PROFILE = "sqlite-readonly"
TEST_MEMORY_APPROVED_PROFILE = "sqlite-approved"
TEST_MEMORY_PROFILES = {TEST_MEMORY_PROFILE, TEST_MEMORY_APPROVED_PROFILE}
MEMORY_APPROVAL_SYNC_ENV = "ZAUR_MEMORY_APPROVAL_SYNC"
TEST_TOOL_PROFILE_CHOICES = {None, TEST_TOOL_PROFILE}
TEST_MEMORY_PROFILE_CHOICES = {None, *TEST_MEMORY_PROFILES}
CONTAINER_ID_RE = re.compile(r"^[0-9a-f]{64}$")
IMAGE_ID_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
CONTEXT_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$")

Runner = Callable[..., subprocess.CompletedProcess[str]]
PopenFactory = Callable[..., subprocess.Popen[bytes]]


class RuntimeControlError(Exception):
    """Sanitized operational error from the isolated runtime manager."""


def _environment(
    home: Path,
    context_name: str,
    *,
    test_tool_profile: str | None = None,
    test_memory_profile: str | None = None,
) -> dict[str, str]:
    """Minimal env for Docker; never forwards the model process's environment."""
    if test_tool_profile not in TEST_TOOL_PROFILE_CHOICES:
        raise RuntimeControlError("unsupported ZAUR test tool profile")
    if test_memory_profile not in TEST_MEMORY_PROFILE_CHOICES:
        raise RuntimeControlError("unsupported ZAUR test memory profile")
    if test_tool_profile is not None and test_memory_profile is not None:
        raise RuntimeControlError(
            "ZAUR test tool and memory profiles are mutually exclusive"
        )
    path = os.environ.get("PATH", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin")
    return {
        "PATH": path,
        "HOME": str(home),
        "DOCKER_CONTEXT": context_name,
        "ZAUR_MODEL_NAME": MODEL_NAME,
        "ZAUR_MODEL_CONTEXT": str(MODEL_CONTEXT_TOKENS),
        "ZAUR_MODEL_MAX_OUTPUT_TOKENS": str(MODEL_MAX_OUTPUT_TOKENS),
        "ZAUR_INFERENCE_PROFILE": INFERENCE_PROFILE,
        "ZAUR_LLM_BASE_URL": INFERENCE_URL,
        "ZAUR_LLM_MODE": "ollama",
        "OLLAMA_NO_CLOUD": "1",
        # Compose receives the exact same operator-selected value as the host broker.
        # Empty is the ordinary locked profile; caller environment is never inherited.
        TEST_TOOL_PROFILE_ENV: test_tool_profile or "",
        TEST_MEMORY_PROFILE_ENV: test_memory_profile or "",
        MEMORY_APPROVAL_SYNC_ENV: (
            "1" if test_memory_profile == TEST_MEMORY_APPROVED_PROFILE else ""
        ),
    }


def _account_home() -> Path:
    """Resolve the OS account home, not a HOME value scoped by ZAUR's CLI."""
    try:
        value = Path(pwd.getpwuid(os.getuid()).pw_dir)
    except (KeyError, OSError):
        raise RuntimeControlError(
            "could not resolve the host account home safely"
        ) from None
    if not value.is_absolute() or not value.is_dir():
        raise RuntimeControlError("host account home is unavailable")
    return value


def _parse_compose_env(service: Mapping[str, Any]) -> dict[str, str]:
    raw = service.get("environment", {})
    if isinstance(raw, list):
        result: dict[str, str] = {}
        for item in raw:
            if not isinstance(item, str) or "=" not in item:
                raise RuntimeControlError(
                    "isolated Compose environment has an invalid entry"
                )
            key, value = item.split("=", 1)
            if not key or key in result:
                raise RuntimeControlError(
                    "isolated Compose environment has a duplicate or empty key"
                )
            result[key] = value
        return result
    if isinstance(raw, dict):
        if any(
            not isinstance(key, str) or not key or value is None
            for key, value in raw.items()
        ):
            raise RuntimeControlError(
                "isolated Compose environment has an invalid key or value"
            )
        return {key: str(value) for key, value in raw.items()}
    raise RuntimeControlError("isolated Compose environment has an invalid shape")


def _expected_compose_environment(
    test_tool_profile: str | None = None,
    test_memory_profile: str | None = None,
) -> dict[str, str]:
    if test_tool_profile not in TEST_TOOL_PROFILE_CHOICES:
        raise RuntimeControlError("unsupported ZAUR test tool profile")
    if test_memory_profile not in TEST_MEMORY_PROFILE_CHOICES:
        raise RuntimeControlError("unsupported ZAUR test memory profile")
    if test_tool_profile is not None and test_memory_profile is not None:
        raise RuntimeControlError(
            "ZAUR test tool and memory profiles are mutually exclusive"
        )
    return {
        "HOME": "/home/zaur",
        "HERMES_HOME": HERMES_HOME,
        "HERMES_RUNTIME_PROFILE": "zaur-locked",
        "HERMES_RUNTIME_ROOT": "/opt/zaur/hermes-runtime",
        "XDG_STATE_HOME": HERMES_HOME + "/state",
        "ZAUR_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
        "ZAUR_DEFAULT_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
        "ZAUR_LLM_BASE_URL": INFERENCE_URL,
        "ZAUR_MODEL_NAME": MODEL_NAME,
        "ZAUR_MODEL_CONTEXT": str(MODEL_CONTEXT_TOKENS),
        "ZAUR_MODEL_MAX_OUTPUT_TOKENS": str(MODEL_MAX_OUTPUT_TOKENS),
        "ZAUR_HERMES_BIN": HERMES_COMMAND,
        "ZAUR_LIVE_OLLAMA": "1",
        "ZAUR_INFERENCE_PROFILE": INFERENCE_PROFILE,
        "OLLAMA_NO_CLOUD": "1",
        TEST_TOOL_PROFILE_ENV: test_tool_profile or "",
        TEST_MEMORY_PROFILE_ENV: test_memory_profile or "",
        MEMORY_APPROVAL_SYNC_ENV: (
            "1" if test_memory_profile == TEST_MEMORY_APPROVED_PROFILE else ""
        ),
    }


def _expected_container_environment(
    test_tool_profile: str | None = None,
    test_memory_profile: str | None = None,
) -> dict[str, str]:
    # Docker inspection includes both the pinned image ENV and Compose overrides.
    return {
        **CONTAINER_IMAGE_ENV,
        **_expected_compose_environment(test_tool_profile, test_memory_profile),
    }


def _container_test_profiles(
    container: Mapping[str, Any],
) -> tuple[str | None, str | None]:
    """Read only the declared test profiles from a verified-shaped inspect object."""
    config = container.get("Config")
    if not isinstance(config, dict):
        raise RuntimeControlError("Docker inspection has no container config")
    env = _parse_container_environment(config)
    tool_profile = env.get(TEST_TOOL_PROFILE_ENV, "") or None
    memory_profile = env.get(TEST_MEMORY_PROFILE_ENV, "") or None
    if tool_profile not in TEST_TOOL_PROFILE_CHOICES:
        raise RuntimeControlError("runtime container test tool profile is invalid")
    if memory_profile not in TEST_MEMORY_PROFILE_CHOICES:
        raise RuntimeControlError("runtime container test memory profile is invalid")
    if tool_profile is not None and memory_profile is not None:
        raise RuntimeControlError("runtime container has conflicting test profiles")
    return tool_profile, memory_profile


def _parse_container_environment(config: Mapping[str, Any]) -> dict[str, str]:
    raw = config.get("Env")
    if not isinstance(raw, list):
        raise RuntimeControlError("runtime container environment is missing")
    result: dict[str, str] = {}
    for item in raw:
        if not isinstance(item, str) or "=" not in item:
            raise RuntimeControlError("runtime container environment is malformed")
        key, value = item.split("=", 1)
        if not key or key in result:
            raise RuntimeControlError(
                "runtime container environment has a duplicate or empty key"
            )
        result[key] = value
    return result


def _finite_positive_resource(value: Any, *, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise RuntimeControlError(f"isolated Hermes service is missing finite {key}")
    try:
        if key in {"mem_limit", "tmpfs size"} and isinstance(value, str):
            match = re.fullmatch(
                r"\s*([0-9]+(?:\.[0-9]+)?)\s*([kmgt]?i?b|[kmgt])?\s*",
                value,
                re.IGNORECASE,
            )
            if not match:
                raise ValueError
            numeric = float(match.group(1))
            unit = (match.group(2) or "b").lower()
            numeric *= {
                "b": 1,
                "kb": 1000,
                "kib": 1024,
                "mb": 1000**2,
                "mib": 1024**2,
                "gb": 1000**3,
                "gib": 1024**3,
                "k": 1024,
                "m": 1024**2,
                "g": 1024**3,
                "t": 1024**4,
                "tb": 1000**4,
                "tib": 1024**4,
            }[unit]
        else:
            numeric = float(value)
    except (ValueError, KeyError, OverflowError):
        raise RuntimeControlError(
            f"isolated Hermes service has invalid {key}"
        ) from None
    if not math.isfinite(numeric) or numeric <= 0:
        raise RuntimeControlError(
            f"isolated Hermes service requires finite positive {key}"
        )
    return numeric


def _tmpfs_options(value: Any) -> tuple[frozenset[str], int] | None:
    if not isinstance(value, str):
        return None
    flags: set[str] = set()
    size_bytes: int | None = None
    for token in value.split(","):
        item = token.strip().lower()
        if item.startswith("size="):
            try:
                size_bytes = int(_finite_positive_resource(item[5:], key="tmpfs size"))
            except RuntimeControlError:
                return None
        elif item in {"rw", "noexec", "nosuid", "nodev"}:
            flags.add(item)
        else:
            return None
    if size_bytes is None or "rw" not in flags:
        return None
    return frozenset(flags), size_bytes


def _pinned_ubuntu_image(project_root: Path) -> str:
    versions_path = project_root / "versions.env"
    try:
        lines = versions_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        raise RuntimeControlError("pinned build versions are unavailable") from None
    values = [
        line.partition("=")[2] for line in lines if line.startswith("UBUNTU_IMAGE=")
    ]
    if len(values) != 1 or not re.fullmatch(
        r"ubuntu:24\.04@sha256:[0-9a-f]{64}", values[0]
    ):
        raise RuntimeControlError("Ubuntu build image is not pinned by digest")
    return values[0]


def validate_compose_config(
    config: Mapping[str, Any],
    *,
    project_root: Path,
    test_tool_profile: str | None = None,
    test_memory_profile: str | None = None,
) -> None:
    """Check the security properties in resolved Compose, not source YAML text."""
    services = config.get("services")
    if not isinstance(services, dict) or set(services) != {SERVICE_NAME}:
        raise RuntimeControlError(
            "isolated Compose must contain only the Hermes service"
        )
    service = services[SERVICE_NAME]
    if not isinstance(service, dict):
        raise RuntimeControlError("isolated Hermes service configuration is invalid")
    if service.get("image") != ISOLATED_IMAGE:
        raise RuntimeControlError("isolated Hermes image reference is not fixed")
    build = service.get("build")
    if not isinstance(build, dict) or set(build) != {"context", "dockerfile", "args"}:
        raise RuntimeControlError(
            "isolated image build policy has extra or missing inputs"
        )
    build_context = build.get("context")
    if not isinstance(build_context, str) or not Path(build_context).is_absolute():
        raise RuntimeControlError(
            "isolated image build context must be an absolute project path"
        )
    if Path(build_context).resolve() != project_root.resolve():
        raise RuntimeControlError(
            "isolated image build context escapes the ZAUR project"
        )
    if build.get("dockerfile") != "Dockerfile":
        raise RuntimeControlError(
            "isolated image must use the fixed project Dockerfile"
        )
    if build.get("args") != {"UBUNTU_IMAGE": _pinned_ubuntu_image(project_root)}:
        raise RuntimeControlError(
            "isolated image build arguments differ from pinned policy"
        )
    if service.get("secrets") or service.get("configs"):
        raise RuntimeControlError(
            "isolated image build cannot receive secrets or configs"
        )
    if config.get("secrets") or config.get("configs"):
        raise RuntimeControlError("isolated Compose cannot declare secrets or configs")
    if service.get("command") != ["/bin/sleep", "infinity"]:
        raise RuntimeControlError(
            "isolated Hermes container must use the fixed idle command"
        )
    if service.get("init") is not True or service.get("restart") != "no":
        raise RuntimeControlError("isolated Hermes init or restart policy is not fixed")
    if service.get("cap_add") or service.get("devices") or service.get("volumes_from"):
        raise RuntimeControlError(
            "isolated Hermes has extra capabilities or host resources"
        )
    if service.get("pid") == "host" or service.get("ipc") == "host":
        raise RuntimeControlError(
            "isolated Hermes cannot share host process or IPC namespaces"
        )
    tmpfs = service.get("tmpfs")
    if not isinstance(tmpfs, list):
        raise RuntimeControlError("isolated Hermes tmpfs policy is missing")
    seen_tmpfs: dict[str, tuple[frozenset[str], int]] = {}
    for entry in tmpfs:
        if not isinstance(entry, str) or ":" not in entry:
            raise RuntimeControlError("isolated Hermes tmpfs entry is invalid")
        target, options = entry.split(":", 1)
        parsed_options = _tmpfs_options(options)
        if target not in EXPECTED_TMPFS_BYTES or parsed_options is None:
            raise RuntimeControlError("isolated Hermes tmpfs policy is unsafe")
        flags, size_bytes = parsed_options
        if flags != frozenset({"rw", "noexec", "nosuid", "nodev"}):
            raise RuntimeControlError(
                "isolated Hermes tmpfs must disable exec and device access"
            )
        if size_bytes != EXPECTED_TMPFS_BYTES[target]:
            raise RuntimeControlError("isolated Hermes tmpfs size differs from policy")
        seen_tmpfs[target] = parsed_options
    if set(seen_tmpfs) != set(EXPECTED_TMPFS_BYTES):
        raise RuntimeControlError(
            "isolated Hermes must use only bounded /tmp and /run tmpfs"
        )
    if service.get("network_mode") != "none":
        raise RuntimeControlError(
            "isolated Hermes container must use network_mode none"
        )
    if service.get("read_only") is not True:
        raise RuntimeControlError("isolated Hermes root filesystem must be read-only")
    if service.get("privileged") is True or service.get("ports"):
        raise RuntimeControlError(
            "isolated Hermes service must not be privileged or publish ports"
        )
    if "ALL" not in service.get("cap_drop", []):
        raise RuntimeControlError("isolated Hermes service must drop all capabilities")
    if "no-new-privileges:true" not in service.get("security_opt", []):
        raise RuntimeControlError("isolated Hermes service must set no-new-privileges")
    if service.get("user") not in {CONTAINER_UID, "10001"}:
        raise RuntimeControlError("isolated Hermes service must run as UID 10001")
    resource_limits = {
        "pids_limit": MAX_CONTAINER_PIDS,
        "mem_limit": MAX_CONTAINER_MEMORY_BYTES,
        "cpus": MAX_CONTAINER_NANO_CPUS / 1_000_000_000,
    }
    for key, maximum in resource_limits.items():
        effective = _finite_positive_resource(service.get(key), key=key)
        if key == "pids_limit" and not effective.is_integer():
            raise RuntimeControlError("isolated Hermes pids_limit must be an integer")
        if effective > maximum:
            raise RuntimeControlError(f"isolated Hermes {key} exceeds policy maximum")
    expected_volumes = {
        "hermes_data": "/var/lib/zaur/hermes",
    }
    seen_volumes: dict[str, str] = {}
    for volume in service.get("volumes", []):
        if not isinstance(volume, dict):
            raise RuntimeControlError("isolated Hermes mount has an invalid shape")
        source = volume.get("source")
        target = volume.get("target")
        if (
            volume.get("type") != "volume"
            or source != "hermes_data"
            or not isinstance(target, str)
            or not target.startswith("/var/lib/zaur/")
        ):
            raise RuntimeControlError(
                "isolated Hermes has a non-ZAUR or host bind mount"
            )
        seen_volumes[str(source)] = target
    if seen_volumes != expected_volumes:
        raise RuntimeControlError(
            "isolated Hermes must use only its one named ZAUR data volume"
        )
    named_volumes = config.get("volumes")
    expected_volume_name = f"{PROJECT_NAME}_hermes_data"
    if (
        not isinstance(named_volumes, dict)
        or set(named_volumes) != {"hermes_data"}
        or not isinstance(named_volumes["hermes_data"], dict)
        or named_volumes["hermes_data"] != {"name": expected_volume_name}
    ):
        raise RuntimeControlError(
            "isolated Hermes named volume must use the fixed Docker-managed volume"
        )
    if "env_file" in service:
        raise RuntimeControlError(
            "isolated Compose cannot add undeclared env_file variables"
        )
    env = _parse_compose_env(service)
    expected_env = _expected_compose_environment(test_tool_profile, test_memory_profile)
    if set(env) - set(expected_env):
        raise RuntimeControlError(
            "isolated Compose environment has undeclared variables"
        )
    if set(env) != set(expected_env):
        raise RuntimeControlError(
            "isolated Compose environment is missing declared variables"
        )
    if env != expected_env:
        raise RuntimeControlError(
            "isolated Compose environment differs from the fixed policy"
        )
    if env.get("ZAUR_MODEL_NAME") != MODEL_NAME:
        raise RuntimeControlError(
            "isolated Hermes must use the centrally configured Phase 1C model"
        )
    if env.get("ZAUR_MODEL_CONTEXT") != str(MODEL_CONTEXT_TOKENS):
        raise RuntimeControlError("isolated Hermes context size is not fixed")
    if env.get("ZAUR_INFERENCE_PROFILE") != INFERENCE_PROFILE:
        raise RuntimeControlError(
            "isolated Hermes inference profile is missing or incorrect"
        )
    if env.get("ZAUR_LLM_BASE_URL") != INFERENCE_URL:
        raise RuntimeControlError(
            "isolated Hermes inference endpoint is not the fixed loopback relay"
        )
    if env.get("OLLAMA_NO_CLOUD") != "1":
        raise RuntimeControlError("isolated Hermes must disable Ollama cloud features")
    if env.get("XDG_STATE_HOME") != "/var/lib/zaur/hermes/state":
        raise RuntimeControlError("isolated Hermes state directory is not fixed")


def _context_endpoint(value: str, *, home_dir: Path | None = None) -> str:
    try:
        endpoint = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        raise RuntimeControlError("Docker context endpoint is not valid JSON") from None
    if not isinstance(endpoint, dict) or not isinstance(endpoint.get("Host"), str):
        raise RuntimeControlError("Docker context endpoint is missing")
    host = endpoint["Host"]
    if not host.startswith("unix://"):
        raise RuntimeControlError("ZAUR requires a local Unix-socket Docker context")
    socket_path = Path(host.removeprefix("unix://"))
    allowed = {
        Path("/var/run/docker.sock"),
        (home_dir or _account_home()) / ".docker" / "run" / "docker.sock",
    }
    if socket_path not in allowed:
        raise RuntimeControlError(
            "Docker context socket is outside the approved local paths"
        )
    try:
        mode = socket_path.stat().st_mode
    except OSError:
        raise RuntimeControlError(
            "local Docker context socket is unavailable"
        ) from None
    if not stat.S_ISSOCK(mode):
        raise RuntimeControlError("configured Docker endpoint is not a Unix socket")
    return host


def _config_value(container: Mapping[str, Any], key: str) -> str | None:
    config = container.get("Config")
    env = config.get("Env") if isinstance(config, dict) else None
    if not isinstance(env, list):
        return None
    prefix = f"{key}="
    matches = [
        item[len(prefix) :]
        for item in env
        if isinstance(item, str) and item.startswith(prefix)
    ]
    return matches[0] if len(matches) == 1 else None


def validate_container_inspect(
    container: Mapping[str, Any],
    *,
    expected_id: str | None = None,
    expected_image_id: str | None = None,
    require_running: bool = True,
    allow_legacy_config_for_stop: bool = False,
    test_tool_profile: str | None = None,
    test_memory_profile: str | None = None,
) -> str:
    """Validate Docker's effective runtime configuration and project/service identity."""
    container_id = container.get("Id")
    if not isinstance(container_id, str) or not CONTAINER_ID_RE.fullmatch(container_id):
        raise RuntimeControlError("Compose did not resolve one full container ID")
    if expected_id is not None and container_id != expected_id:
        raise RuntimeControlError("Compose container ID changed during validation")
    config = container.get("Config")
    if not isinstance(config, dict):
        raise RuntimeControlError("Docker inspection has no container config")
    labels = config.get("Labels", {})
    if (
        not isinstance(labels, dict)
        or labels.get("com.docker.compose.project") != PROJECT_NAME
    ):
        raise RuntimeControlError("container is not owned by the ZAUR Compose project")
    if labels.get("com.docker.compose.service") != SERVICE_NAME:
        raise RuntimeControlError("container is not the ZAUR Hermes Compose service")
    state = container.get("State", {})
    host = container.get("HostConfig", {})
    if (
        not isinstance(state, dict)
        or not isinstance(host, dict)
        or not isinstance(config, dict)
    ):
        raise RuntimeControlError(
            "Docker inspection returned an invalid container shape"
        )
    if require_running and state.get("Running") is not True:
        raise RuntimeControlError("isolated Hermes container is not running")
    if config.get("User") not in {CONTAINER_UID, "10001"}:
        raise RuntimeControlError("runtime container is not running as UID 10001")
    if config.get("Image") != ISOLATED_IMAGE:
        raise RuntimeControlError("runtime container image reference is not fixed")
    image_id = container.get("Image")
    if not isinstance(image_id, str) or not IMAGE_ID_RE.fullmatch(image_id):
        raise RuntimeControlError("runtime container has no immutable image ID")
    if expected_image_id is not None and image_id != expected_image_id:
        raise RuntimeControlError("runtime container immutable image ID changed")
    actual_environment = _parse_container_environment(config)
    expected_environment = _expected_container_environment(
        test_tool_profile, test_memory_profile
    )
    undeclared_environment = set(actual_environment) - set(expected_environment)
    if undeclared_environment:
        raise RuntimeControlError(
            "runtime container has undeclared environment variables"
        )
    legacy_stop = allow_legacy_config_for_stop and not require_running
    allowed_legacy_missing = (
        {
            "ZAUR_MODEL_CONTEXT",
            "ZAUR_MODEL_MAX_OUTPUT_TOKENS",
            "HERMES_RUNTIME_PROFILE",
            "HERMES_RUNTIME_ROOT",
            "XDG_STATE_HOME",
            TEST_TOOL_PROFILE_ENV,
            TEST_MEMORY_PROFILE_ENV,
            MEMORY_APPROVAL_SYNC_ENV,
        }
        if legacy_stop
        else set()
    )
    missing_environment = set(expected_environment) - set(actual_environment)
    if missing_environment - allowed_legacy_missing:
        raise RuntimeControlError(
            "runtime container is missing declared environment variables"
        )
    environment_error = {
        "ZAUR_MODEL_NAME": "runtime model configuration differs from policy",
        "ZAUR_MODEL_CONTEXT": "runtime context size differs from policy",
        "ZAUR_MODEL_MAX_OUTPUT_TOKENS": "runtime output token limit differs from policy",
        "ZAUR_INFERENCE_PROFILE": "runtime inference profile differs from policy",
        "ZAUR_LLM_BASE_URL": "runtime inference endpoint differs from policy",
        "HERMES_RUNTIME_PROFILE": "runtime profile differs from policy",
        "HERMES_RUNTIME_ROOT": "runtime root differs from policy",
        "OLLAMA_NO_CLOUD": "runtime cloud inference gate differs from policy",
        "XDG_STATE_HOME": "runtime state directory differs from policy",
    }
    for key, expected_value in expected_environment.items():
        if key not in actual_environment or actual_environment[key] == expected_value:
            continue
        if (
            legacy_stop
            and key == "ZAUR_MODEL_CONTEXT"
            and actual_environment[key] == "65536"
        ):
            continue
        raise RuntimeControlError(
            environment_error.get(
                key, "runtime container environment differs from the fixed policy"
            )
        )
    if (
        container.get("Path") != CONTAINER_ENTRYPOINT
        or config.get("Entrypoint") != [CONTAINER_ENTRYPOINT]
        or config.get("Cmd") != ["/bin/sleep", "infinity"]
        or container.get("Args") != ["/bin/sleep", "infinity"]
    ):
        raise RuntimeControlError(
            "runtime container command is not the fixed idle process"
        )
    if host.get("ReadonlyRootfs") is not True:
        raise RuntimeControlError("runtime container root filesystem is writable")
    if host.get("Privileged") is True or host.get("NetworkMode") != "none":
        raise RuntimeControlError("runtime container has privileged or network access")
    if "ALL" not in host.get("CapDrop", []):
        raise RuntimeControlError(
            "runtime container capabilities were not fully dropped"
        )
    if (
        host.get("CapAdd")
        or host.get("PidMode") == "host"
        or host.get("IpcMode") == "host"
    ):
        raise RuntimeControlError(
            "runtime container shares host resources or adds capabilities"
        )
    if "no-new-privileges:true" not in host.get("SecurityOpt", []):
        raise RuntimeControlError("runtime container lacks no-new-privileges")
    if host.get("PortBindings") not in (None, {}, []):
        raise RuntimeControlError("runtime container publishes ports")
    effective_limits = {
        "PidsLimit": MAX_CONTAINER_PIDS,
        "Memory": MAX_CONTAINER_MEMORY_BYTES,
        "NanoCpus": MAX_CONTAINER_NANO_CPUS,
    }
    if any(
        type(host.get(key)) is not int or host[key] <= 0 for key in effective_limits
    ):
        raise RuntimeControlError("runtime container resource limits are not effective")
    if any(host[key] > maximum for key, maximum in effective_limits.items()):
        raise RuntimeControlError(
            "runtime container resource limits exceed policy maximum"
        )
    if host.get("Devices") not in (None, []) or host.get("VolumesFrom") not in (
        None,
        [],
    ):
        raise RuntimeControlError("runtime container has device or inherited mounts")
    if host.get("Binds") != [f"{PROJECT_NAME}_hermes_data:/var/lib/zaur/hermes:rw"]:
        raise RuntimeControlError(
            "runtime container bind declaration differs from the fixed named ZAUR volume"
        )
    effective_tmpfs = host.get("Tmpfs")
    if not isinstance(effective_tmpfs, dict) or set(effective_tmpfs) != set(
        EXPECTED_TMPFS_BYTES
    ):
        raise RuntimeControlError("runtime container tmpfs mounts differ from policy")
    for target, expected_size in EXPECTED_TMPFS_BYTES.items():
        parsed_options = _tmpfs_options(effective_tmpfs[target])
        if (
            parsed_options is None
            or parsed_options[0] != frozenset({"rw", "noexec", "nosuid", "nodev"})
            or parsed_options[1] != expected_size
        ):
            raise RuntimeControlError(
                "runtime container tmpfs options differ from policy"
            )
    mounts = container.get("Mounts", [])
    if not isinstance(mounts, list):
        raise RuntimeControlError("runtime container mount list is invalid")
    seen_mounts: dict[str, str] = {}
    seen_inspected_tmpfs: set[str] = set()
    for mount in mounts:
        if not isinstance(mount, dict):
            raise RuntimeControlError("runtime container mount entry is invalid")
        if mount.get("Type") == "tmpfs":
            destination = mount.get("Destination")
            if destination not in EXPECTED_TMPFS_BYTES:
                raise RuntimeControlError(
                    "runtime container has an unapproved tmpfs mount"
                )
            seen_inspected_tmpfs.add(destination)
            continue
        if (
            mount.get("Type") != "volume"
            or mount.get("Name") != f"{PROJECT_NAME}_hermes_data"
            or mount.get("Destination") != "/var/lib/zaur/hermes"
            or mount.get("Driver") != "local"
            or mount.get("RW") is not True
            or mount.get("Source")
            != f"/var/lib/docker/volumes/{PROJECT_NAME}_hermes_data/_data"
        ):
            raise RuntimeControlError(
                "runtime container has an unapproved, host-backed, or read-only data mount"
            )
        seen_mounts[str(mount.get("Name"))] = str(mount.get("Destination"))
    if seen_mounts != {
        f"{PROJECT_NAME}_hermes_data": "/var/lib/zaur/hermes",
    }:
        raise RuntimeControlError(
            "runtime container does not have the single isolated ZAUR data volume"
        )
    if seen_inspected_tmpfs and seen_inspected_tmpfs != set(EXPECTED_TMPFS_BYTES):
        raise RuntimeControlError("runtime container tmpfs mount list is incomplete")
    if _config_value(container, "ZAUR_MODEL_NAME") != MODEL_NAME:
        raise RuntimeControlError(
            "runtime model configuration does not match the Phase 1C model"
        )
    model_context = _config_value(container, "ZAUR_MODEL_CONTEXT")
    if model_context != str(MODEL_CONTEXT_TOKENS) and not (
        allow_legacy_config_for_stop
        and not require_running
        and model_context in {None, "65536"}
    ):
        raise RuntimeControlError("runtime context size does not match local policy")
    model_output_tokens = _config_value(container, "ZAUR_MODEL_MAX_OUTPUT_TOKENS")
    if model_output_tokens != str(MODEL_MAX_OUTPUT_TOKENS) and not (
        allow_legacy_config_for_stop
        and not require_running
        and model_output_tokens is None
    ):
        raise RuntimeControlError(
            "runtime output token limit does not match local policy"
        )
    if _config_value(container, "ZAUR_INFERENCE_PROFILE") != INFERENCE_PROFILE:
        raise RuntimeControlError(
            "runtime inference profile is not the isolated profile"
        )
    if _config_value(container, "ZAUR_LLM_BASE_URL") != INFERENCE_URL:
        raise RuntimeControlError(
            "runtime inference endpoint is not the fixed local relay"
        )
    if _config_value(container, "OLLAMA_NO_CLOUD") != "1":
        raise RuntimeControlError("runtime cloud inference gate is missing")
    state_dir = _config_value(container, "XDG_STATE_HOME")
    if state_dir != HERMES_HOME + "/state" and not (
        allow_legacy_config_for_stop
        and not require_running
        and state_dir in (None, "/home/zaur/.local/state")
    ):
        raise RuntimeControlError("runtime Hermes state directory is not fixed")
    return container_id


@dataclass(frozen=True)
class RuntimeRecord:
    container_id: str
    docker_context: str
    image_id: str
    broker_pid: int
    broker_started: str
    broker_command: tuple[str, ...]
    test_tool_profile: str | None = None
    test_memory_profile: str | None = None


class RuntimeSupervisor:
    """Manage the single isolated ZAUR Compose container and its owned exec broker."""

    def __init__(
        self,
        *,
        project_root: Path,
        docker_context: str,
        state_dir: Path,
        runner: Runner = subprocess.run,
        popen: PopenFactory = subprocess.Popen,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        docker_binary: str | None = None,
        test_tool_profile: str | None = None,
        test_memory_profile: str | None = None,
    ) -> None:
        if not CONTEXT_NAME_RE.fullmatch(docker_context):
            raise RuntimeControlError("a named local Docker context is required")
        self.project_root = project_root.resolve()
        self.context = docker_context
        self.state_dir = state_dir
        self.host_home = _account_home()
        self.runner = runner
        self.popen = popen
        self.sleep = sleep
        self.monotonic = monotonic
        self.test_tool_profile: str | None = None
        self.test_memory_profile: str | None = None
        binary = docker_binary or shutil.which("docker")
        if (
            not binary
            or not Path(binary).is_absolute()
            or not os.access(binary, os.X_OK)
        ):
            raise RuntimeControlError("Docker CLI executable is unavailable")
        self.docker = str(Path(binary).resolve())
        # The broker uses the literal `docker` command; constrain resolution to the
        # already selected executable and system utilities, never the caller's PATH.
        self._configure_test_profiles(test_tool_profile, test_memory_profile)
        self.env["PATH"] = f"{Path(self.docker).parent}:/usr/sbin:/usr/bin:/sbin:/bin"
        self.record_path = state_dir / "isolated-runtime.json"
        self.image_record_path = state_dir / "isolated-image.json"
        self.lock_path = state_dir / "isolated-runtime.lock"
        self.log_path = state_dir / "isolated-runtime.log"
        self.build_log_path = state_dir / "install-build.log"
        self.compose_base = [
            self.docker,
            "--context",
            self.context,
            "compose",
            "--project-name",
            PROJECT_NAME,
            "--project-directory",
            str(self.project_root),
            "--env-file",
            str(self.project_root / "versions.env"),
            "-f",
            str(self.project_root / ISOLATED_COMPOSE_FILE),
        ]

    def _configure_test_profiles(
        self,
        tool_profile: str | None,
        memory_profile: str | None,
    ) -> None:
        if tool_profile not in TEST_TOOL_PROFILE_CHOICES:
            raise RuntimeControlError("unsupported ZAUR test tool profile")
        if memory_profile not in TEST_MEMORY_PROFILE_CHOICES:
            raise RuntimeControlError("unsupported ZAUR test memory profile")
        if tool_profile is not None and memory_profile is not None:
            raise RuntimeControlError(
                "ZAUR test tool and memory profiles are mutually exclusive"
            )
        self.test_tool_profile = tool_profile
        self.test_memory_profile = memory_profile
        self.env = _environment(
            self.host_home,
            self.context,
            test_tool_profile=tool_profile,
            test_memory_profile=memory_profile,
        )
        if hasattr(self, "docker"):
            self.env["PATH"] = (
                f"{Path(self.docker).parent}:/usr/sbin:/usr/bin:/sbin:/bin"
            )

    @contextmanager
    def _locked(self) -> Generator[None, None, None]:
        self._ensure_state_dir()
        descriptor = os.open(
            self.lock_path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600
        )
        try:
            os.fchmod(descriptor, 0o600)
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def _ensure_state_dir(self) -> None:
        try:
            self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            info = self.state_dir.lstat()
        except OSError:
            raise RuntimeControlError(
                "ZAUR runtime state directory is unavailable"
            ) from None
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise RuntimeControlError(
                "ZAUR runtime state directory must be user-owned mode 0700"
            )

    def _run(
        self,
        argv: Sequence[str],
        *,
        timeout: float = COMMAND_TIMEOUT_SECONDS,
        check: bool = True,
        env: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        try:
            result = self.runner(
                list(argv),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                env=self.env if env is None else env,
                shell=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeControlError(
                f"command failed safely ({type(error).__name__})"
            ) from None
        if check and result.returncode != 0:
            raise RuntimeControlError(
                f"fixed runtime command exited {result.returncode}"
            )
        return result

    def _validate_context(self) -> None:
        result = self._run(
            [
                self.docker,
                "context",
                "inspect",
                self.context,
                "--format",
                "{{json .Endpoints.docker}}",
            ]
        )
        _context_endpoint(result.stdout.strip(), home_dir=self.host_home)
        info = self._run(
            [self.docker, "--context", self.context, "info", "--format", "{{json .}}"]
        )
        try:
            payload = json.loads(info.stdout)
        except json.JSONDecodeError:
            raise RuntimeControlError("Docker engine identity is invalid") from None
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("ServerVersion"), str)
            or not payload["ServerVersion"]
            or payload.get("OSType") != "linux"
        ):
            raise RuntimeControlError(
                "Docker context does not identify a local Linux engine"
            )

    def _compose(
        self,
        *args: str,
        timeout: float = COMMAND_TIMEOUT_SECONDS,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        return self._run([*self.compose_base, *args], timeout=timeout, check=check)

    def _require_installed_image(self) -> str:
        expected_id = self._read_image_record()
        image_id = self._tagged_image_id()
        if image_id != expected_id:
            raise RuntimeControlError(
                "isolated image tag changed after the verified install; run `zaur macos install` again"
            )
        return image_id

    def _tagged_image_id(self) -> str:
        result = self._run(
            [
                self.docker,
                "--context",
                self.context,
                "image",
                "inspect",
                "--format",
                "{{.Id}}",
                ISOLATED_IMAGE,
            ],
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeControlError(
                "isolated Hermes image is absent; run `zaur macos install` first"
            )
        image_id = result.stdout.strip()
        if not IMAGE_ID_RE.fullmatch(image_id):
            raise RuntimeControlError(
                "installed isolated Hermes image has no immutable image ID"
            )
        return image_id

    def _write_image_record(self, image_id: str) -> None:
        if not IMAGE_ID_RE.fullmatch(image_id):
            raise RuntimeControlError("installed image ID is invalid")
        payload = {
            "image": ISOLATED_IMAGE,
            "image_id": image_id,
            "docker_context": self.context,
        }
        descriptor, temporary = tempfile.mkstemp(
            prefix=".isolated-image-", dir=self.state_dir
        )
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.image_record_path)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def _read_image_record(self) -> str:
        try:
            descriptor = os.open(
                self.image_record_path,
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
            )
        except OSError:
            raise RuntimeControlError(
                "verified image identity is missing or unsafe; run `zaur macos install` first"
            ) from None
        try:
            info = os.fstat(descriptor)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or info.st_mode & 0o077
                or info.st_size > 4096
            ):
                raise RuntimeControlError("verified image identity is unsafe")
            with os.fdopen(descriptor, "r", encoding="utf-8", closefd=False) as stream:
                payload = json.load(stream)
        except (OSError, json.JSONDecodeError):
            raise RuntimeControlError("verified image identity is invalid") from None
        finally:
            os.close(descriptor)
        if (
            not isinstance(payload, dict)
            or payload.get("image") != ISOLATED_IMAGE
            or payload.get("docker_context") != self.context
            or not isinstance(payload.get("image_id"), str)
            or not IMAGE_ID_RE.fullmatch(payload["image_id"])
        ):
            raise RuntimeControlError("verified image identity does not match policy")
        return payload["image_id"]

    def _validate_compose(self) -> None:
        result = self._compose("config", "--format", "json")
        try:
            config = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise RuntimeControlError(
                "resolved isolated Compose config is invalid JSON"
            ) from None
        if not isinstance(config, dict):
            raise RuntimeControlError("resolved isolated Compose config is invalid")
        validate_compose_config(
            config,
            project_root=self.project_root,
            test_tool_profile=self.test_tool_profile,
            test_memory_profile=self.test_memory_profile,
        )

    def _run_logged_build(
        self, argv: Sequence[str], *, timeout: float
    ) -> tuple[int, Path, bool, bool]:
        """Capture bounded build output and atomically persist it with private mode."""
        self._ensure_state_dir()
        try:
            process = self.popen(
                list(argv),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=self.env,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
        except OSError:
            raise RuntimeControlError("could not start the fixed image build") from None
        if process.stdout is None:
            raise RuntimeControlError("image build output stream is unavailable")
        output_stream = process.stdout
        captured = bytearray()
        truncated = False
        read_error = False

        def drain() -> None:
            nonlocal truncated, read_error
            try:
                while True:
                    chunk = output_stream.read(64 * 1024)
                    if not chunk:
                        break
                    captured.extend(chunk)
                    if len(captured) > MAX_BUILD_LOG_BYTES:
                        del captured[: len(captured) - MAX_BUILD_LOG_BYTES]
                        truncated = True
            except OSError:
                read_error = True

        reader = threading.Thread(
            target=drain, name="zaur-image-build-log", daemon=True
        )
        reader.start()
        timed_out = False
        try:
            return_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                if os.getpgid(process.pid) == process.pid:
                    os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                try:
                    if os.getpgid(process.pid) == process.pid:
                        os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    raise RuntimeControlError(
                        "image build process group did not stop after bounded cleanup"
                    ) from None
            return_code = process.returncode if process.returncode is not None else 124
        finally:
            reader.join(timeout=3.0)
            if reader.is_alive():
                try:
                    process.stdout.close()
                except OSError:
                    pass
                reader.join(timeout=1.0)
        if reader.is_alive() or read_error:
            raise RuntimeControlError(
                "could not finish collecting bounded image build output"
            )
        try:
            process.stdout.close()
        except OSError:
            pass
        ansi = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
        safe = ansi.sub(b"", bytes(captured))
        safe = bytes(byte for byte in safe if byte in (9, 10, 13) or byte >= 32)
        if truncated:
            safe = (
                f"[build output truncated to the final {MAX_BUILD_LOG_BYTES} bytes]\n".encode()
                + safe
            )
        descriptor, temporary = tempfile.mkstemp(
            prefix=".install-build-", dir=self.state_dir
        )
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(safe)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.build_log_path)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
        return return_code, self.build_log_path, truncated, timed_out

    def install(self) -> str:
        """Build the pinned isolated Hermes image only; never start services or pull models."""
        with self._locked():
            self._validate_context()
            self._validate_compose()
            code, log_path, truncated, timed_out = self._run_logged_build(
                [
                    *self.compose_base,
                    "build",
                    "--progress",
                    "plain",
                    "--pull=false",
                    SERVICE_NAME,
                ],
                timeout=BUILD_TIMEOUT_SECONDS,
            )
            if timed_out:
                raise RuntimeControlError(
                    f"isolated image build timed out; output: {log_path}"
                )
            if code != 0:
                suffix = " (truncated)" if truncated else ""
                raise RuntimeControlError(
                    f"isolated image build exited {code}{suffix}; output: {log_path}"
                )
            self._write_image_record(self._tagged_image_id())
        return f"Isolated ZAUR Hermes image built; output: {log_path}. No model was started."

    def _container_id(self) -> str | None:
        result = self._compose("ps", "-a", "-q", SERVICE_NAME)
        ids = [row.strip() for row in result.stdout.splitlines() if row.strip()]
        if not ids:
            return None
        if len(ids) != 1 or not CONTAINER_ID_RE.fullmatch(ids[0]):
            raise RuntimeControlError(
                "Compose did not return one full Hermes container ID"
            )
        return ids[0]

    def _retire_container_for_rebuilt_image(self, expected_image_id: str) -> None:
        """Remove only a verified stopped container whose immutable image is stale.

        This intentionally omits ``--volumes`` so the ZAUR data volume survives an
        image rebuild.
        """
        container_id = self._container_id()
        if container_id is None:
            return
        inspected = self._inspect(container_id)
        tool_profile, memory_profile = _container_test_profiles(inspected)
        validate_container_inspect(
            inspected,
            expected_id=container_id,
            require_running=False,
            allow_legacy_config_for_stop=True,
            test_tool_profile=tool_profile,
            test_memory_profile=memory_profile,
        )
        state = inspected.get("State", {})
        if not isinstance(state, dict) or state.get("Running") is not False:
            raise RuntimeControlError(
                "cannot replace an unverified running isolated container"
            )
        if inspected.get("Image") == expected_image_id:
            return
        self._compose("rm", "--force", SERVICE_NAME)
        if self._container_id() is not None:
            raise RuntimeControlError(
                "stale isolated container remained after safe replacement"
            )

    def _inspect(self, container_id: str) -> dict[str, Any]:
        if not CONTAINER_ID_RE.fullmatch(container_id):
            raise RuntimeControlError("invalid full container ID")
        result = self._run(
            [
                self.docker,
                "--context",
                self.context,
                "inspect",
                "--type",
                "container",
                container_id,
                "--format",
                "{{json .}}",
            ]
        )
        try:
            value = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise RuntimeControlError(
                "Docker inspection returned invalid JSON"
            ) from None
        if not isinstance(value, dict):
            raise RuntimeControlError("Docker inspection returned an invalid container")
        return value

    def _validated_container(
        self,
        expected: str | None = None,
        *,
        expected_image_id: str | None = None,
    ) -> str:
        container_id = self._container_id()
        if container_id is None:
            raise RuntimeControlError("isolated Hermes container does not exist")
        value = self._inspect(container_id)
        return validate_container_inspect(
            value,
            expected_id=expected,
            expected_image_id=expected_image_id,
            test_tool_profile=self.test_tool_profile,
            test_memory_profile=self.test_memory_profile,
        )

    def _exec_base(self, container_id: str) -> list[str]:
        return [
            self.docker,
            "--context",
            self.context,
            "exec",
            "--user",
            CONTAINER_UID,
            container_id,
        ]

    def _probe(self, container_id: str, mode: str) -> bool:
        if mode not in {"gateway-isolated", "hermes-isolated"}:
            raise RuntimeControlError("invalid isolated health probe")
        result = self._run(
            [*self._exec_base(container_id), "python3", HEALTH_SCRIPT, mode],
            timeout=8.0,
            check=False,
        )
        return result.returncode == 0

    def _gateway_attachable(self, container_id: str) -> bool:
        """Prove Hermes RPC discovery works; discard the short-lived ticket in memory."""
        result = self._run(
            [
                *self._exec_base(container_id),
                HERMES_COMMAND,
                "gateway",
                "attach",
                "--json",
                "--timeout",
                "2",
            ],
            timeout=6.0,
            check=False,
        )
        if result.returncode != 0:
            return False
        if len(result.stdout) > 8192:
            raise RuntimeControlError("gateway attach response exceeded its limit")
        try:
            payload = json.loads(result.stdout)
            if not isinstance(payload, dict):
                raise TypeError
            url = payload.get("url")
            ticket = payload.get("ticket")
            parsed_url = urlsplit(url)
            port = parsed_url.port
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            raise RuntimeControlError("gateway attach response is invalid") from None
        if (
            not isinstance(payload, dict)
            or payload.get("state") != "ready"
            or not isinstance(ticket, str)
            or not 16 <= len(ticket) <= 512
            or parsed_url.scheme != "ws"
            or parsed_url.hostname != "127.0.0.1"
            or port is None
            or parsed_url.path != "/api/ws"
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise RuntimeControlError("gateway attach response violates local policy")
        # The ticket is a one-use credential. It is intentionally neither returned nor logged.
        return True

    def _wait_gateway_attach(self, container_id: str, timeout: float) -> None:
        deadline = self.monotonic() + timeout
        while self.monotonic() <= deadline:
            if self._gateway_attachable(container_id):
                return
            self.sleep(POLL_INTERVAL_SECONDS * 2)
        raise RuntimeControlError("Hermes gateway attach did not become ready")

    def _resolve_chat_python(self, container_id: str) -> str:
        resolver = (
            "import os,pathlib,sys; root=pathlib.Path(os.environ.get('HERMES_HOME','"
            + HERMES_HOME
            + "')); "
            "items=sorted(root.glob('installs/*/environments/*/venv/bin/python')); "
            "ok=len(items)==1 and items[0].is_file() and os.access(items[0],os.X_OK); "
            "print(items[0] if ok else '',end=''); sys.exit(0 if ok else 1)"
        )
        result = self._run(
            [*self._exec_base(container_id), "python3", "-c", resolver],
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        candidate = result.stdout.strip()
        if (
            result.returncode != 0
            or not candidate.startswith(HERMES_HOME + "/installs/")
            or "\n" in candidate
        ):
            raise RuntimeControlError(
                "runtime must contain exactly one pinned Hermes Python environment"
            )
        parts = Path(candidate).parts
        if len(parts) < len(Path(HERMES_HOME).parts) + 7 or parts[-3:] != (
            "venv",
            "bin",
            "python",
        ):
            raise RuntimeControlError(
                "resolved Hermes Python path is outside the pinned environment layout"
            )
        return candidate

    def _broker_command(self, container_id: str) -> tuple[str, ...]:
        return (
            str(Path(sys.executable).resolve()),
            str((self.project_root / "scripts/macos/stdio_ollama_bridge.py").resolve()),
            "broker",
            "--container-id",
            container_id,
        )

    def _normalize_broker_command(
        self, command: Sequence[str]
    ) -> tuple[str, ...] | None:
        """Normalize only the known Homebrew symlink spelling of Python argv[0]."""
        script = str(
            (self.project_root / "scripts/macos/stdio_ollama_bridge.py").resolve()
        )
        if (
            len(command) != 5
            or command[1] != script
            or command[2] != "broker"
            or command[3] != "--container-id"
            or not CONTAINER_ID_RE.fullmatch(command[4])
        ):
            return None
        try:
            executable = str(Path(command[0]).resolve(strict=True))
            expected = str(Path(sys.executable).resolve(strict=True))
        except OSError:
            return None
        # macOS reports the framework's Python.app executable in `ps` even when
        # the process was started through its versioned `bin/python3.x` launcher.
        framework_binary = str(
            Path(expected).parent.parent / "Resources/Python.app/Contents/MacOS/Python"
        )
        if command[0] not in {expected, framework_binary} and executable != expected:
            return None
        return (expected, *command[1:])

    def _ps_identity(self, pid: int) -> tuple[str, tuple[str, ...]] | None:
        if pid <= 1:
            return None
        result = self._run(
            [
                "/bin/ps",
                "-ww",
                "-p",
                str(pid),
                "-o",
                "uid=",
                "-o",
                "lstart=",
                "-o",
                "command=",
            ],
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        if result.returncode != 0:
            return None
        line = result.stdout.strip()
        if not line:
            return None
        # macOS prints the numeric owner, five lstart fields, then argv.
        parts = line.split(None, 6)
        if len(parts) != 7:
            return None
        try:
            owner = int(parts[0])
        except ValueError:
            return None
        if owner != os.getuid():
            return None
        started = " ".join(parts[1:6])
        try:
            command = tuple(shlex.split(parts[6]))
        except ValueError:
            return None
        return started, command

    def _record(self) -> RuntimeRecord | None:
        try:
            descriptor = os.open(
                self.record_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            )
        except FileNotFoundError:
            return None
        except OSError:
            raise RuntimeControlError(
                "runtime identity record cannot be opened safely"
            ) from None
        try:
            info = os.fstat(descriptor)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or info.st_mode & 0o077
            ):
                raise RuntimeControlError(
                    "runtime identity record permissions are unsafe"
                )
            with os.fdopen(descriptor, "r", encoding="utf-8", closefd=False) as stream:
                payload = json.load(stream)
        except (OSError, json.JSONDecodeError):
            raise RuntimeControlError("runtime identity record is invalid") from None
        finally:
            os.close(descriptor)
        try:
            record = RuntimeRecord(
                container_id=payload["container_id"],
                docker_context=payload["docker_context"],
                image_id=payload["image_id"],
                broker_pid=payload["broker_pid"],
                broker_started=payload["broker_started"],
                broker_command=tuple(payload["broker_command"]),
                test_tool_profile=payload.get("test_tool_profile"),
                test_memory_profile=payload.get("test_memory_profile"),
            )
        except (TypeError, KeyError):
            raise RuntimeControlError(
                "runtime identity record has invalid fields"
            ) from None
        if (
            not CONTAINER_ID_RE.fullmatch(record.container_id)
            or record.docker_context != self.context
            or not isinstance(record.image_id, str)
            or not IMAGE_ID_RE.fullmatch(record.image_id)
            or type(record.broker_pid) is not int
            or record.broker_pid <= 1
            or record.test_tool_profile not in TEST_TOOL_PROFILE_CHOICES
            or record.test_memory_profile not in TEST_MEMORY_PROFILE_CHOICES
            or (
                record.test_tool_profile is not None
                and record.test_memory_profile is not None
            )
            or self._normalize_broker_command(record.broker_command)
            != self._broker_command(record.container_id)
        ):
            raise RuntimeControlError(
                "runtime identity record does not match this runtime"
            )
        return record

    def _broker_matches(self, record: RuntimeRecord) -> bool:
        identity = self._ps_identity(record.broker_pid)
        return (
            identity is not None
            and identity[0] == record.broker_started
            and self._normalize_broker_command(identity[1])
            == self._broker_command(record.container_id)
            and self._normalize_broker_command(record.broker_command)
            == self._broker_command(record.container_id)
        )

    def _find_exact_brokers(
        self, container_id: str | None = None
    ) -> list[tuple[int, str, tuple[str, ...]]]:
        script = str(
            (self.project_root / "scripts/macos/stdio_ollama_bridge.py").resolve()
        )
        candidate_result = self._run(
            ["/usr/bin/pgrep", "-f", re.escape(script)],
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        if candidate_result.returncode == 1 and not candidate_result.stdout.strip():
            return []
        if candidate_result.returncode != 0:
            raise RuntimeControlError("could not verify broker process cleanup")
        candidate_pids: list[int] = []
        for value in candidate_result.stdout.splitlines():
            try:
                candidate_pids.append(int(value.strip()))
            except ValueError:
                raise RuntimeControlError("broker process listing is invalid") from None
        if not candidate_pids or len(candidate_pids) > 16:
            raise RuntimeControlError("broker process listing is outside safe limits")
        matches: list[tuple[int, str, tuple[str, ...]]] = []
        for pid in candidate_pids:
            result = self._run(
                [
                    "/bin/ps",
                    "-ww",
                    "-p",
                    str(pid),
                    "-o",
                    "uid=",
                    "-o",
                    "lstart=",
                    "-o",
                    "command=",
                ],
                timeout=COMMAND_TIMEOUT_SECONDS,
                check=False,
            )
            if result.returncode != 0:
                continue
            fields = result.stdout.strip().split(None, 6)
            if len(fields) != 7:
                raise RuntimeControlError("broker process identity is invalid")
            try:
                owner = int(fields[0])
                command = tuple(shlex.split(fields[6]))
            except (ValueError, IndexError):
                raise RuntimeControlError(
                    "broker process identity is invalid"
                ) from None
            if script not in command or "broker" not in command:
                continue
            if owner != os.getuid():
                raise RuntimeControlError(
                    "a broker-like process has unexpected ownership; refusing to signal"
                )
            normalized = self._normalize_broker_command(command)
            if normalized is None or (
                container_id is not None
                and normalized != self._broker_command(container_id)
            ):
                raise RuntimeControlError(
                    "a broker-like process has unexpected arguments; refusing to signal"
                )
            started = " ".join(fields[1:6])
            matches.append((pid, started, normalized))
            if len(matches) > 4:
                raise RuntimeControlError(
                    "too many isolated broker processes were found"
                )
        return matches

    def _write_record(self, record: RuntimeRecord) -> None:
        payload = {
            "container_id": record.container_id,
            "docker_context": record.docker_context,
            "image_id": record.image_id,
            "broker_pid": record.broker_pid,
            "broker_started": record.broker_started,
            "broker_command": list(record.broker_command),
            "test_tool_profile": record.test_tool_profile,
            "test_memory_profile": record.test_memory_profile,
        }
        encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        fd, temporary = tempfile.mkstemp(
            prefix=".isolated-runtime-", dir=self.state_dir
        )
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.record_path)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def _remove_record(self) -> None:
        try:
            self.record_path.unlink()
        except FileNotFoundError:
            pass

    def start(self) -> str:
        with self._locked():
            self._validate_context()
            self._validate_compose()
            return self._start_locked()

    def _start_locked(self) -> str:
        self._run(
            [
                sys.executable,
                str(self.project_root / "scripts/macos/zaur_runtime_checks.py"),
                "ollama",
            ],
            timeout=12.0,
        )
        record = self._record()
        target_profiles = (self.test_tool_profile, self.test_memory_profile)
        if (
            record
            and (
                record.test_tool_profile,
                record.test_memory_profile,
            )
            != target_profiles
        ):
            raise RuntimeControlError(
                "runtime is already identified with a different test profile; use restart to change it"
            )
        if record and self._broker_matches(record):
            try:
                container_id = self._validated_container(
                    record.container_id, expected_image_id=record.image_id
                )
                if self._probe(container_id, "gateway-isolated"):
                    if not self._probe(container_id, "hermes-isolated"):
                        self._start_gateway_exec(container_id)
                        self._wait_probe(
                            container_id, "hermes-isolated", START_TIMEOUT_SECONDS
                        )
                    self._wait_gateway_attach(container_id, 12.0)
                    return self._running_message(already=True)
            except RuntimeControlError:
                pass
            self._stop_locked(record, allow_stale_image=True)
            self._configure_test_profiles(*target_profiles)
        elif record:
            self._stop_locked(record, allow_stale_image=True)
            self._configure_test_profiles(*target_profiles)
        elif self._container_id() is not None:
            # Recover a container left behind before a PID record was written.
            self._stop_locked(None, allow_stale_image=True)
            self._configure_test_profiles(*target_profiles)
        image_id = self._require_installed_image()
        self._retire_container_for_rebuilt_image(image_id)
        self._compose(
            "up",
            "-d",
            "--no-deps",
            "--no-build",
            SERVICE_NAME,
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
        try:
            container_id = self._validated_container(expected_image_id=image_id)
        except RuntimeControlError:
            self._compose("stop", SERVICE_NAME, check=False)
            raise
        try:
            self._runtime_preflight(container_id)
        except RuntimeControlError:
            self._compose("stop", SERVICE_NAME, check=False)
            raise
        broker_command = self._broker_command(container_id)
        log_descriptor = os.open(
            self.log_path,
            os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        os.fchmod(log_descriptor, 0o600)
        try:
            broker = self.popen(
                broker_command,
                stdin=subprocess.DEVNULL,
                stdout=log_descriptor,
                stderr=subprocess.STDOUT,
                close_fds=True,
                start_new_session=True,
                env=self.env,
            )
        except OSError:
            os.close(log_descriptor)
            self._compose("stop", SERVICE_NAME)
            raise RuntimeControlError(
                "could not start the fixed Ollama stdio broker"
            ) from None
        os.close(log_descriptor)
        identity = self._wait_process_identity(broker.pid, broker_command, 2.0)
        if identity is None:
            self._terminate_verified_process(broker.pid, broker_command, None)
            self._compose("stop", SERVICE_NAME)
            raise RuntimeControlError("could not verify broker process identity")
        record = RuntimeRecord(
            container_id,
            self.context,
            image_id,
            broker.pid,
            identity,
            tuple(broker_command),
            self.test_tool_profile,
            self.test_memory_profile,
        )
        self._write_record(record)
        try:
            self._wait_probe(container_id, "gateway-isolated", START_TIMEOUT_SECONDS)
            self._start_gateway_exec(container_id)
            self._wait_probe(container_id, "hermes-isolated", START_TIMEOUT_SECONDS)
            self._wait_gateway_attach(container_id, 12.0)
        except RuntimeControlError:
            self._stop_locked(record)
            raise
        return self._running_message()

    def _profile_label(self) -> str:
        if self.test_tool_profile is not None:
            return f"test-tool={self.test_tool_profile}"
        if self.test_memory_profile is not None:
            return f"test-memory={self.test_memory_profile}"
        return "test-profiles=disabled"

    def _running_message(self, *, already: bool = False) -> str:
        prefix = (
            "ZAUR isolated runtime is already running"
            if already
            else "ZAUR isolated runtime started"
        )
        return f"{prefix} ({self._profile_label()}) with local Ollama."

    def _wait_process_identity(
        self, pid: int, command: Sequence[str], timeout: float
    ) -> str | None:
        deadline = self.monotonic() + timeout
        while self.monotonic() <= deadline:
            identity = self._ps_identity(pid)
            if identity and identity[1] == tuple(command):
                return identity[0]
            self.sleep(POLL_INTERVAL_SECONDS)
        return None

    def _start_gateway_exec(self, container_id: str) -> None:
        self._run(
            [
                self.docker,
                "--context",
                self.context,
                "exec",
                "--detach",
                "--user",
                CONTAINER_UID,
                container_id,
                "python3",
                GATEWAY_SUPERVISOR_SCRIPT,
                "run",
            ],
            timeout=COMMAND_TIMEOUT_SECONDS,
        )

    def _runtime_preflight(self, container_id: str) -> None:
        result = self._run(
            [
                *self._exec_base(container_id),
                "python3",
                GATEWAY_SUPERVISOR_SCRIPT,
                "check-runtime",
            ],
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeControlError(
                "isolated writable-path preflight failed; check fixed runtime logs"
            )

    def _gateway_control(self, container_id: str, action: str) -> int:
        if action not in {"stop", "status"}:
            raise RuntimeControlError("invalid isolated gateway control action")
        result = self._run(
            [
                *self._exec_base(container_id),
                "python3",
                GATEWAY_SUPERVISOR_SCRIPT,
                action,
            ],
            timeout=STOP_TIMEOUT_SECONDS + 4,
            check=False,
        )
        return result.returncode

    def _wait_probe(self, container_id: str, mode: str, timeout: float) -> None:
        deadline = self.monotonic() + timeout
        while self.monotonic() <= deadline:
            if self._probe(container_id, mode):
                return
            self.sleep(POLL_INTERVAL_SECONDS)
        raise RuntimeControlError(
            f"isolated {mode} did not become healthy within the deadline"
        )

    def _terminate_verified_process(
        self,
        pid: int,
        command: Sequence[str],
        started: str | None,
    ) -> bool:
        identity = self._ps_identity(pid)
        if identity is None:
            return True
        if identity[1] != tuple(command) or (
            started is not None and identity[0] != started
        ):
            return False
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            return True
        except OSError:
            return False
        deadline = self.monotonic() + STOP_TIMEOUT_SECONDS
        while self.monotonic() < deadline:
            current = self._ps_identity(pid)
            if current is None:
                return True
            if current[1] != tuple(command) or (
                started is not None and current[0] != started
            ):
                return False
            self.sleep(POLL_INTERVAL_SECONDS)
        current = self._ps_identity(pid)
        if current == identity:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                return True
            except OSError:
                return False
            deadline = self.monotonic() + 2.0
            while self.monotonic() < deadline:
                if self._ps_identity(pid) is None:
                    return True
                self.sleep(POLL_INTERVAL_SECONDS)
        return False

    def _stop_locked(
        self, record: RuntimeRecord | None, *, allow_stale_image: bool = False
    ) -> str:
        active_id = self._container_id()
        if active_id is None:
            if record is not None:
                raise RuntimeControlError(
                    "runtime record exists but its Compose container is unavailable"
                )
            if self._find_exact_brokers():
                raise RuntimeControlError(
                    "no Compose container exists but an isolated broker is still active"
                )
            return "ZAUR isolated runtime is not running."
        if record is not None and active_id != record.container_id:
            raise RuntimeControlError(
                "runtime record does not identify the Compose Hermes service"
            )
        container_id = record.container_id if record is not None else active_id
        inspected = self._inspect(container_id)
        profiles = (
            (record.test_tool_profile, record.test_memory_profile)
            if record is not None
            else _container_test_profiles(inspected)
        )
        self._configure_test_profiles(*profiles)
        trusted_image_id: str | None = None
        try:
            trusted_image_id = (
                record.image_id if record is not None else self._read_image_record()
            )
        except RuntimeControlError:
            # Missing/corrupt build metadata must not prevent stopping a container
            # whose Compose identity and effective security configuration validate.
            # It disables the in-container graceful stop below.
            pass
        if not allow_stale_image and trusted_image_id is None:
            raise RuntimeControlError("runtime has no trusted immutable image ID")
        image_is_trusted = inspected.get("Image") == trusted_image_id
        validate_container_inspect(
            inspected,
            expected_id=container_id,
            expected_image_id=(None if allow_stale_image else trusted_image_id),
            require_running=False,
            allow_legacy_config_for_stop=True,
            test_tool_profile=self.test_tool_profile,
            test_memory_profile=self.test_memory_profile,
        )
        if inspected.get("State", {}).get("Running") is True and image_is_trusted:
            try:
                stop_code = self._gateway_control(container_id, "stop")
                if (
                    stop_code == 0
                    and self._gateway_control(container_id, "status") == 0
                ):
                    raise RuntimeControlError(
                        "gateway supervisor reported healthy after its stop request"
                    )
            except RuntimeControlError:
                # The exact project container remains the cleanup boundary if graceful
                # gateway shutdown is unavailable or cannot be verified.
                pass
        result = self._compose("stop", SERVICE_NAME, check=False)
        if result.returncode != 0:
            raise RuntimeControlError(f"Compose stop exited {result.returncode}")
        inspect = self._inspect(container_id)
        if (
            inspect.get("Id") != container_id
            or inspect.get("State", {}).get("Running") is not False
        ):
            raise RuntimeControlError(
                "Compose did not verify that the isolated container stopped"
            )
        if record is not None and self._broker_matches(record):
            if not self._terminate_verified_process(
                record.broker_pid,
                self._broker_command(container_id),
                record.broker_started,
            ):
                raise RuntimeControlError(
                    "broker process identity changed; it was not signalled"
                )
        # A crash between Popen and the identity-record write can leave one broker.
        # Only an exact argv, current-user process for this full container ID may be
        # signalled; all other broker-like candidates fail closed above.
        for pid, started, command in self._find_exact_brokers(container_id):
            if not self._terminate_verified_process(pid, command, started):
                raise RuntimeControlError(
                    "an exact isolated broker did not stop after the container stopped"
                )
        if self._find_exact_brokers(container_id):
            raise RuntimeControlError("an isolated broker remains after stop")
        self._remove_record()
        return (
            f"ZAUR isolated runtime stopped ({self._profile_label()}); "
            "container state retained."
        )

    def stop(self) -> str:
        with self._locked():
            self._validate_context()
            record = self._record()
            # Stopping is allowed when a rebuilt image made the recorded immutable
            # ID stale, but guest code runs only if the inspected image still matches
            # the locally recorded build. Compose stop remains the cleanup boundary.
            return self._stop_locked(record, allow_stale_image=True)

    def restart(
        self,
        *,
        test_tool_profile: str | None = None,
        test_memory_profile: str | None = None,
        profiles_explicit: bool = False,
    ) -> str:
        if type(profiles_explicit) is not bool:
            raise RuntimeControlError("runtime profile selection is invalid")
        requested = (test_tool_profile, test_memory_profile)
        if profiles_explicit and (
            test_tool_profile not in TEST_TOOL_PROFILE_CHOICES
            or test_memory_profile not in TEST_MEMORY_PROFILE_CHOICES
            or (test_tool_profile is not None and test_memory_profile is not None)
        ):
            raise RuntimeControlError(
                "runtime test profiles are invalid or conflicting"
            )
        with self._locked():
            self._validate_context()
            record = self._record()
            if profiles_explicit:
                target = requested
            elif record is not None:
                target = (record.test_tool_profile, record.test_memory_profile)
            else:
                target = (None, None)
            # Validate and stop using the currently running profile; then apply the
            # requested profile before creating both the container and host broker.
            current = (
                (record.test_tool_profile, record.test_memory_profile)
                if record is not None
                else (None, None)
            )
            self._configure_test_profiles(*current)
            self._validate_compose()
            self._stop_locked(record, allow_stale_image=True)
            self._configure_test_profiles(*target)
            self._validate_compose()
            return self._start_locked()

    def status(self) -> str:
        with self._locked():
            self._validate_context()
            record = self._record()
            if record is None:
                container_id = self._container_id()
                if container_id is None:
                    if self._find_exact_brokers():
                        return "orphaned-broker-running"
                    return "stopped"
                try:
                    orphan = self._inspect(container_id)
                    profiles = _container_test_profiles(orphan)
                    self._configure_test_profiles(*profiles)
                    validate_container_inspect(
                        orphan,
                        expected_id=container_id,
                        expected_image_id=self._require_installed_image(),
                        require_running=False,
                        test_tool_profile=self.test_tool_profile,
                        test_memory_profile=self.test_memory_profile,
                    )
                except RuntimeControlError:
                    return "orphan-container-invalid"
                return (
                    f"orphaned-container-running ({self._profile_label()})"
                    if orphan.get("State", {}).get("Running") is True
                    else f"orphaned-container-stopped ({self._profile_label()})"
                )
            self._configure_test_profiles(
                record.test_tool_profile, record.test_memory_profile
            )
            if not self._broker_matches(record):
                return f"stale-broker-record ({self._profile_label()})"
            try:
                container_id = self._validated_container(
                    record.container_id, expected_image_id=record.image_id
                )
            except RuntimeControlError:
                return "container-unavailable"
            if not self._probe(container_id, "gateway-isolated"):
                return "inference-unhealthy"
            if not self._probe(container_id, "hermes-isolated"):
                return "engine-unhealthy"
            if not self._gateway_attachable(container_id):
                return "engine-unhealthy"
            return f"running ({self._profile_label()})"

    def health(self) -> str:
        state = self.status()
        if not state.startswith("running ("):
            raise RuntimeControlError(f"isolated runtime health failed ({state})")
        return f"ZAUR isolated runtime and local Ollama are healthy: {state}"

    def logs(self, *, follow: bool = False) -> int:
        with self._locked():
            self._validate_context()
            record = self._record()
            if record is None or not self._broker_matches(record):
                raise RuntimeControlError("no verified ZAUR runtime logs are available")
            self._configure_test_profiles(
                record.test_tool_profile, record.test_memory_profile
            )
            container_id = self._validated_container(
                record.container_id, expected_image_id=record.image_id
            )
        args = [
            *self._exec_base(container_id),
            "tail",
            "-n",
            "100",
        ]
        if follow:
            args.append("-f")
        args.append(f"{HERMES_HOME}/logs/gateway.log")
        try:
            return subprocess.run(
                args,
                env=self.env,
                stdin=None,
                stdout=None,
                stderr=None,
                timeout=None if follow else COMMAND_TIMEOUT_SECONDS,
                check=False,
                shell=False,
            ).returncode
        except (OSError, subprocess.TimeoutExpired):
            raise RuntimeControlError(
                "could not read the fixed Hermes log path"
            ) from None

    def memory_review(
        self,
        action: str,
        pending_id: str | None = None,
        expected_digest: str | None = None,
    ) -> int:
        """Review exactly one staged memory write from the isolated operator profile."""
        if action not in {"pending", "preview", "approve", "reject"}:
            raise RuntimeControlError("unsupported ZAUR memory review action")
        if action == "pending":
            if pending_id is not None or expected_digest is not None:
                raise RuntimeControlError(
                    "pending does not accept a memory ID or digest"
                )
        elif not isinstance(pending_id, str) or not re.fullmatch(
            r"[a-f0-9]{8}", pending_id
        ):
            raise RuntimeControlError("memory review requires one valid pending ID")
        if action == "approve":
            if not isinstance(expected_digest, str) or not re.fullmatch(
                r"[a-f0-9]{64}", expected_digest
            ):
                raise RuntimeControlError("memory approval requires a preview digest")
        elif expected_digest is not None:
            raise RuntimeControlError(
                "this memory review action does not accept a digest"
            )

        with self._locked():
            self._validate_context()
            record = self._record()
            if (
                record is None
                or record.test_memory_profile != TEST_MEMORY_APPROVED_PROFILE
                or not self._broker_matches(record)
            ):
                raise RuntimeControlError(
                    "memory review requires a running sqlite-approved test profile"
                )
            self._configure_test_profiles(
                record.test_tool_profile, record.test_memory_profile
            )
            container_id = self._validated_container(
                record.container_id, expected_image_id=record.image_id
            )
            if not self._probe(container_id, "hermes-isolated"):
                raise RuntimeControlError("ZAUR Engine is not healthy")
            python = self._resolve_chat_python(container_id)

        command = [
            self.docker,
            "--context",
            self.context,
            "exec",
            "--user",
            CONTAINER_UID,
            container_id,
            python,
            MEMORY_ADMIN_SCRIPT,
            action,
        ]
        if pending_id is not None:
            command.append(pending_id)
        if expected_digest is not None:
            command.append(expected_digest)
        result = self._run(command, timeout=MEMORY_ADMIN_TIMEOUT_SECONDS, check=False)
        if len(result.stdout.encode("utf-8", errors="replace")) > 8_192:
            raise RuntimeControlError("memory review result exceeded its output limit")
        if result.returncode != 0:
            raise RuntimeControlError("ZAUR memory review was refused or failed")
        output = result.stdout.strip()
        if not output or "\n" in output or "\r" in output:
            raise RuntimeControlError("ZAUR memory review returned an invalid result")
        try:
            response = json.loads(output)
        except json.JSONDecodeError:
            raise RuntimeControlError(
                "ZAUR memory review returned an invalid result"
            ) from None
        if not isinstance(response, dict):
            raise RuntimeControlError("ZAUR memory review returned an invalid result")
        if action == "pending":
            ids = response.get("ids")
            count = response.get("count")
            if (
                set(response) != {"action", "count", "ids"}
                or response.get("action") != "pending"
                or type(count) is not int
                or not isinstance(ids, list)
                or count != len(ids)
                or count > 100
                or not all(
                    isinstance(item, str) and re.fullmatch(r"[a-f0-9]{8}", item)
                    for item in ids
                )
                or len(set(ids)) != len(ids)
            ):
                raise RuntimeControlError(
                    "ZAUR memory review returned an invalid result"
                )
            ids_text = ",".join(ids)
            print(
                f"Pending memory approvals: {count}"
                + (f" ({ids_text})" if ids_text else "")
            )
            return 0
        if action == "preview":
            operation = response.get("operation")
            base_is_valid = (
                response.get("action") == "preview"
                and response.get("id") == pending_id
                and isinstance(response.get("digest"), str)
                and re.fullmatch(r"[a-f0-9]{64}", response["digest"])
                and isinstance(response.get("summary"), str)
                and len(response["summary"]) <= 512
                and response.get("target") in {"memory", "user"}
            )
            if operation in {"add", "batch"}:
                contents = response.get("contents")
                valid_operation = (
                    set(response)
                    == {
                        "action",
                        "id",
                        "digest",
                        "summary",
                        "operation",
                        "target",
                        "contents",
                    }
                    and isinstance(contents, list)
                    and 1 <= len(contents) <= 64
                    and all(isinstance(item, str) and item.strip() for item in contents)
                    and sum(len(item.encode("utf-8")) for item in contents) <= 5_000
                )
            elif operation in {"patch", "remove"}:
                before, after = response.get("before"), response.get("after")
                valid_operation = (
                    set(response)
                    == {
                        "action",
                        "id",
                        "digest",
                        "summary",
                        "operation",
                        "target",
                        "before",
                        "after",
                    }
                    and isinstance(before, str)
                    and bool(before.strip())
                    and (
                        (operation == "remove" and after is None)
                        or (
                            operation == "patch"
                            and isinstance(after, str)
                            and bool(after.strip())
                        )
                    )
                    and len(before.encode("utf-8"))
                    + (len(after.encode("utf-8")) if isinstance(after, str) else 0)
                    <= 5_000
                )
            else:
                valid_operation = False
            if not base_is_valid or not valid_operation:
                raise RuntimeControlError(
                    "ZAUR memory review returned an invalid preview"
                )
            print(json.dumps(response, ensure_ascii=True, indent=2))
            return 0
        expected_status = "approved" if action == "approve" else "rejected"
        expected_fields = {"action", "id", "status"}
        journal_state: str | None = None
        if action == "reject":
            expected_fields.add("journal")
            journal_state = response.get("journal")
        if (
            set(response) != expected_fields
            or response.get("action") != action
            or response.get("id") != pending_id
            or response.get("status") != expected_status
            or (
                action == "reject"
                and journal_state not in {"cleared-or-absent", "retained-ambiguous"}
            )
        ):
            raise RuntimeControlError("ZAUR memory review returned an invalid result")
        print(
            f"Memory {expected_status}: {pending_id}"
            + (f" (journal={journal_state})" if journal_state is not None else "")
        )
        return 0

    def _cancel_chat_in_container(self, container_id: str, nonce: str) -> bool:
        """Signal only the guest chat process carrying this one-use nonce."""
        if not CONTAINER_ID_RE.fullmatch(container_id) or not re.fullmatch(
            r"[A-Za-z0-9_-]{40,64}", nonce
        ):
            return False
        child_env = dict(self.env)
        child_env[CHAT_CANCEL_NONCE_ENV] = nonce
        try:
            result = self._run(
                [
                    self.docker,
                    "--context",
                    self.context,
                    "exec",
                    "--user",
                    CONTAINER_UID,
                    "--env",
                    CHAT_CANCEL_NONCE_ENV,
                    container_id,
                    "/usr/bin/python3",
                    "-c",
                    CHAT_CANCEL_HELPER,
                ],
                timeout=12.0,
                check=False,
                env=child_env,
            )
        except RuntimeControlError:
            return False
        return result.returncode == 0

    def chat(
        self,
        prompt: str | None,
        *,
        interactive: bool = False,
        resume_session: str | None = None,
        show_session_key: bool = False,
        metrics_json: bool = False,
    ) -> int:
        if interactive == (prompt is not None):
            raise RuntimeControlError(
                "choose exactly one of prompt or interactive chat"
            )
        if resume_session is not None and not re.fullmatch(
            r"[A-Za-z0-9._:-]{1,256}", resume_session
        ):
            raise RuntimeControlError("stored ZAUR session key is invalid")
        if type(show_session_key) is not bool:
            raise RuntimeControlError("session-key display flag is invalid")
        if type(metrics_json) is not bool:
            raise RuntimeControlError("metrics display flag is invalid")
        if prompt is not None and (
            not prompt.strip() or "\0" in prompt or len(prompt.encode("utf-8")) > 20_000
        ):
            raise RuntimeControlError("chat prompt must contain 1..20000 characters")
        cancel_nonce = secrets.token_urlsafe(32)
        with self._locked():
            self._validate_context()
            record = self._record()
            if record is None or not self._broker_matches(record):
                raise RuntimeControlError("ZAUR runtime must be running before chat")
            self._configure_test_profiles(
                record.test_tool_profile, record.test_memory_profile
            )
            container_id = self._validated_container(
                record.container_id, expected_image_id=record.image_id
            )
            if not self._probe(container_id, "hermes-isolated"):
                raise RuntimeControlError("ZAUR Engine is not healthy")
            if not self._gateway_attachable(container_id):
                raise RuntimeControlError("ZAUR Engine gateway is not attachable")
            python = self._resolve_chat_python(container_id)
        profile_env_args: list[str] = []
        if record.test_tool_profile is not None:
            profile_env_args.extend(
                ("--env", f"{TEST_TOOL_PROFILE_ENV}={record.test_tool_profile}")
            )
        if record.test_memory_profile is not None:
            profile_env_args.extend(
                ("--env", f"{TEST_MEMORY_PROFILE_ENV}={record.test_memory_profile}")
            )
        command = [
            self.docker,
            "--context",
            self.context,
            "exec",
            "--interactive",
            "--user",
            CONTAINER_UID,
            "--env",
            f"ZAUR_HERMES_BIN={HERMES_COMMAND}",
            "--env",
            f"ZAUR_MODEL_NAME={MODEL_NAME}",
            "--env",
            f"ZAUR_LLM_BASE_URL={INFERENCE_URL}",
            "--env",
            f"ZAUR_INFERENCE_PROFILE={INFERENCE_PROFILE}",
            "--env",
            "ZAUR_LIVE_OLLAMA=1",
            "--env",
            "OLLAMA_NO_CLOUD=1",
            "--env",
            CHAT_CANCEL_NONCE_ENV,
            *profile_env_args,
            container_id,
            python,
            LIVE_CHAT_SCRIPT,
        ]
        # The gateway inherits only supervisor-approved operator profiles. The chat client
        # needs the same verified profile to validate session.info and tools.show; it comes
        # from the runtime record, never from chat/RPC input.
        if interactive:
            command.insert(4, "--tty")
        command.append("--interactive" if interactive else "--prompt-stdin")
        if resume_session is not None:
            command.extend(("--resume-session", resume_session))
        if show_session_key:
            command.append("--show-session-key")
        if metrics_json:
            command.append("--metrics-json")
        try:
            child = subprocess.Popen(
                command,
                env={**self.env, CHAT_CANCEL_NONCE_ENV: cancel_nonce},
                stdin=None if interactive else subprocess.PIPE,
                stdout=None,
                stderr=None,
                shell=False,
                text=False,
            )
            try:
                if interactive:
                    return child.wait(timeout=CHAT_TIMEOUT_SECONDS)
                child.communicate(
                    input=prompt.encode("utf-8") if prompt is not None else None,
                    timeout=CHAT_TIMEOUT_SECONDS,
                )
                return child.wait(timeout=0)
            except KeyboardInterrupt:
                acknowledged = self._cancel_chat_in_container(
                    container_id, cancel_nonce
                )
                _reap_chat_process(child, graceful_signal=signal.SIGINT)
                status = (
                    "Chat de ZAUR cancelado."
                    if acknowledged
                    else "No se pudo confirmar la cancelación de ZAUR; la inferencia podría seguir activa."
                )
                print(status, file=sys.stderr, flush=True)
                return 130
            except subprocess.TimeoutExpired:
                acknowledged = self._cancel_chat_in_container(
                    container_id, cancel_nonce
                )
                _reap_chat_process(child, graceful_signal=signal.SIGTERM)
                suffix = (
                    "cancelación confirmada"
                    if acknowledged
                    else "cancelación no confirmada"
                )
                raise RuntimeControlError(
                    f"ZAUR superó el límite de 30 minutos; {suffix}"
                ) from None
        except subprocess.TimeoutExpired:
            raise RuntimeControlError(
                "ZAUR chat exceeded its 30-minute bound"
            ) from None
        except OSError:
            raise RuntimeControlError(
                "could not attach to the isolated ZAUR chat client"
            ) from None


def _reap_chat_process(child: subprocess.Popen[bytes], *, graceful_signal: int) -> None:
    """Stop and reap only the exact Docker exec child created for this chat."""
    if child.poll() is not None:
        return
    try:
        child.send_signal(graceful_signal)
    except ProcessLookupError:
        pass
    try:
        child.wait(timeout=5.0)
        return
    except subprocess.TimeoutExpired:
        pass
    child.terminate()
    try:
        child.wait(timeout=2.0)
        return
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait(timeout=2.0)


def default_state_dir() -> Path:
    return (
        _account_home()
        / "Library"
        / "Application Support"
        / "ZAUR"
        / "isolated-runtime"
    )


def execute(
    action: str,
    *,
    project_root: Path | None = None,
    docker_context: str,
    state_dir: Path | None = None,
    prompt: str | None = None,
    interactive: bool = False,
    resume_session: str | None = None,
    show_session_key: bool = False,
    metrics_json: bool = False,
    follow: bool = False,
    test_tool_profile: str | None = None,
    test_memory_profile: str | None = None,
    profiles_explicit: bool = False,
    memory_action: str | None = None,
    memory_id: str | None = None,
    memory_digest: str | None = None,
) -> str | int:
    """Stable entrypoint for ``scripts/macos/zaur``; accepts actions, never commands."""
    if profiles_explicit and action not in {"start", "restart"}:
        raise RuntimeControlError(
            "test profiles are accepted only by start and restart"
        )
    if test_tool_profile not in TEST_TOOL_PROFILE_CHOICES:
        raise RuntimeControlError("unsupported ZAUR test tool profile")
    if test_memory_profile not in TEST_MEMORY_PROFILE_CHOICES:
        raise RuntimeControlError("unsupported ZAUR test memory profile")
    if test_tool_profile is not None and test_memory_profile is not None:
        raise RuntimeControlError(
            "ZAUR test tool and memory profiles are mutually exclusive"
        )
    if action == "memory":
        if memory_action not in {"pending", "preview", "approve", "reject"}:
            raise RuntimeControlError("unsupported ZAUR memory review action")
        if (memory_action == "pending") != (memory_id is None):
            raise RuntimeControlError("ZAUR memory review arguments are invalid")
        if memory_id is not None and not re.fullmatch(r"[a-f0-9]{8}", memory_id):
            raise RuntimeControlError("ZAUR memory review ID is invalid")
        if memory_action == "approve":
            if memory_digest is None or not re.fullmatch(
                r"[a-f0-9]{64}", memory_digest
            ):
                raise RuntimeControlError("memory approval requires a preview digest")
        elif memory_digest is not None:
            raise RuntimeControlError("memory digest is only valid for approval")
    elif (
        memory_action is not None or memory_id is not None or memory_digest is not None
    ):
        raise RuntimeControlError("memory review arguments are only valid for memory")
    expected_root = Path(__file__).resolve().parents[2]
    selected_root = (project_root or expected_root).resolve()
    if selected_root != expected_root:
        raise RuntimeControlError("runtime project root must be this ZAUR checkout")
    runtime = RuntimeSupervisor(
        project_root=selected_root,
        docker_context=docker_context,
        state_dir=state_dir or default_state_dir(),
        test_tool_profile=(
            test_tool_profile if action == "start" and profiles_explicit else None
        ),
        test_memory_profile=(
            test_memory_profile if action == "start" and profiles_explicit else None
        ),
    )
    actions: dict[str, Callable[[], str | int]] = {
        "install": runtime.install,
        "start": runtime.start,
        "stop": runtime.stop,
        "restart": lambda: runtime.restart(
            test_tool_profile=test_tool_profile,
            test_memory_profile=test_memory_profile,
            profiles_explicit=profiles_explicit,
        ),
        "status": runtime.status,
        "health": runtime.health,
        "logs": lambda: runtime.logs(follow=follow),
        "memory": lambda: runtime.memory_review(
            memory_action or "", memory_id, memory_digest
        ),
        "chat": lambda: runtime.chat(
            prompt,
            interactive=interactive,
            resume_session=resume_session,
            show_session_key=show_session_key,
            metrics_json=metrics_json,
        ),
    }
    selected = actions.get(action)
    if selected is None:
        raise RuntimeControlError("unsupported ZAUR isolated runtime action")
    return selected()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "install",
            "start",
            "stop",
            "restart",
            "status",
            "health",
            "logs",
            "memory",
            "chat",
        ),
    )
    parser.add_argument(
        "--project-root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    parser.add_argument("--docker-context", required=True)
    parser.add_argument("--state-dir", type=Path, default=default_state_dir())
    parser.add_argument("--follow", action="store_true")
    parser.add_argument(
        "--memory-action", choices=("pending", "preview", "approve", "reject")
    )
    parser.add_argument("--memory-id")
    parser.add_argument("--memory-digest")
    parser.add_argument(
        "--test-tool-profile",
        choices=("none", TEST_TOOL_PROFILE),
        help="operator-only locked test profile (default: none; lifecycle commands only)",
    )
    parser.add_argument(
        "--test-memory-profile",
        choices=("none", *sorted(TEST_MEMORY_PROFILES)),
        help="operator-only memory fixture profile: sqlite-readonly or sqlite-approved (default: none; lifecycle commands only)",
    )
    chat_mode = parser.add_mutually_exclusive_group()
    chat_mode.add_argument("--prompt")
    chat_mode.add_argument("--interactive", action="store_true")
    parser.add_argument("--resume-session")
    parser.add_argument("--show-session-key", action="store_true")
    parser.add_argument("--metrics-json", action="store_true")
    args = parser.parse_args(argv)
    profiles_explicit = (
        args.test_tool_profile is not None or args.test_memory_profile is not None
    )
    if profiles_explicit and args.command not in {"start", "restart"}:
        parser.error("test profiles are accepted only by start and restart")
    test_tool_profile = (
        TEST_TOOL_PROFILE if args.test_tool_profile == TEST_TOOL_PROFILE else None
    )
    test_memory_profile = (
        args.test_memory_profile
        if args.test_memory_profile in TEST_MEMORY_PROFILES
        else None
    )
    if test_tool_profile is not None and test_memory_profile is not None:
        parser.error("choose at most one ZAUR test profile")
    try:
        result = execute(
            args.command,
            project_root=args.project_root,
            docker_context=args.docker_context,
            state_dir=args.state_dir,
            prompt=args.prompt,
            interactive=args.interactive,
            resume_session=args.resume_session,
            show_session_key=args.show_session_key,
            metrics_json=args.metrics_json,
            follow=args.follow,
            test_tool_profile=test_tool_profile,
            test_memory_profile=test_memory_profile,
            profiles_explicit=profiles_explicit,
            memory_action=args.memory_action,
            memory_id=args.memory_id,
            memory_digest=args.memory_digest,
        )
        if isinstance(result, int):
            return result
        print(result)
    except RuntimeControlError as error:
        print(f"zaur-isolated-runtime: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
