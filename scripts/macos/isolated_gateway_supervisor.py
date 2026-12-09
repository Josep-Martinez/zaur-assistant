#!/usr/bin/env python3
"""Identity-checked foreground supervisor for Hermes in the isolated container."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any, Sequence


HERMES_COMMAND = "/home/zaur/.local/bin/hermes"
HERMES_HOME = "/var/lib/zaur/hermes"
TEST_TOOL_PROFILE_ENV = "ZAUR_TEST_TOOL_PROFILE"
TEST_MEMORY_PROFILE_ENV = "ZAUR_TEST_MEMORY_PROFILE"
MEMORY_APPROVAL_SYNC_ENV = "ZAUR_MEMORY_APPROVAL_SYNC"
SUPERVISOR_PATH = "/opt/zaur/scripts/macos/isolated_gateway_supervisor.py"
STATE_PATH = Path("/tmp/zaur-isolated-gateway.json")
LOCK_PATH = Path("/tmp/zaur-isolated-gateway.lock")
LOG_PATH = Path(HERMES_HOME) / "logs" / "zaur-isolated-gateway.log"
STOP_TIMEOUT_SECONDS = 8.0
POLL_INTERVAL_SECONDS = 0.1
HERMES_BOOTSTRAP = (
    "import os, sys, runpy; os.environ.pop('PYTHONHOME', None); "
    "os.environ.pop('PYTHONPATH', None); os.environ.pop('VIRTUAL_ENV', None); "
    "sys.path.insert(0, '/opt/hermes-agent'); "
    "sys._hermes_pin_default_home = True; import hermes_bootstrap; "
    "os.environ.get('HERMES_HOME') or os.environ.__setitem__('HERMES_HOME', "
    "str(__import__('hermes_constants').get_default_hermes_root())); "
    "runpy.run_module('hermes_cli.main', run_name='__main__', alter_sys=True)"
)


class SupervisorError(Exception):
    """Sanitized gateway supervision error."""


def check_runtime() -> int:
    """Verify fixed temp mounts and writable ZAUR temp path as UID 10001."""
    try:
        tmp = Path("/tmp").stat()
        run = Path("/run").stat()
        if (
            tmp.st_uid != 0
            or tmp.st_gid != 0
            or stat.S_IMODE(tmp.st_mode) != 0o1777
            or run.st_uid != 0
            or run.st_gid != 0
            or stat.S_IMODE(run.st_mode) != 0o755
            or not os.access("/tmp", os.W_OK | os.X_OK)
        ):
            raise SupervisorError(
                "isolated temporary mount permissions differ from policy"
            )
        descriptor, temporary = tempfile.mkstemp(
            prefix=".zaur-runtime-check-", dir="/tmp"
        )
        os.close(descriptor)
        os.unlink(temporary)
    except OSError:
        raise SupervisorError(
            "isolated temporary mount is not writable by UID 10001"
        ) from None
    print("isolated-runtime-check=ok", flush=True)
    return 0


def _record_error(message: str) -> None:
    """Persist only fixed, sanitized supervisor errors in ZAUR state."""
    try:
        LOG_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(
            LOG_PATH,
            os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        try:
            os.fchmod(descriptor, 0o600)
            os.write(descriptor, (message[:1024] + "\n").encode("utf-8"))
        finally:
            os.close(descriptor)
    except OSError:
        pass


def _process_start(pid: int) -> str | None:
    try:
        stat_text = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
        fields = stat_text[stat_text.rfind(")") + 2 :].split()
        if len(fields) <= 19:
            return None
        return fields[19]
    except (OSError, UnicodeError):
        return None


def _process_argv(pid: int) -> tuple[str, ...] | None:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
        if not raw:
            return None
        return tuple(
            part.decode("utf-8", errors="strict")
            for part in raw.rstrip(b"\0").split(b"\0")
        )
    except (OSError, UnicodeError):
        return None


def _process_matches(pid: int, started: str, expected_argv: Sequence[str]) -> bool:
    return _process_start(pid) == started and _process_argv(pid) == tuple(expected_argv)


def _child_argv() -> tuple[str, ...]:
    """Resolve the exact command exposed by the pinned Hermes launcher.

    Hermes publishes this JSON machine boundary so supervisors do not need to
    guess whether the launcher is a shell script, venv entry point, or managed
    Python runtime. The resulting argv is still constrained to ZAUR's fixed
    gateway command and the interpreter store under the dedicated state root.
    """
    try:
        result = subprocess.run(
            [HERMES_COMMAND, "--print-runtime-command", "gateway", "run"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            timeout=8,
            check=False,
            env=_trusted_child_environment(),
        )
        value = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        raise SupervisorError(
            "pinned Hermes launcher cannot resolve its runtime"
        ) from None
    if (
        result.returncode != 0
        or not isinstance(value, list)
        or not all(isinstance(part, str) for part in value)
    ):
        raise SupervisorError(
            "pinned Hermes launcher returned an invalid runtime command"
        )
    argv = tuple(value)
    if not _is_child_argv(argv):
        raise SupervisorError("pinned Hermes launcher resolved outside the runtime")
    return argv


def _trusted_child_environment() -> dict[str, str]:
    tool_profile = os.environ.get(TEST_TOOL_PROFILE_ENV, "")
    memory_profile = os.environ.get(TEST_MEMORY_PROFILE_ENV, "")
    memory_sync = os.environ.get(MEMORY_APPROVAL_SYNC_ENV, "")
    if tool_profile not in {"", "calculator"}:
        raise SupervisorError("isolated Hermes test tool profile is invalid")
    if memory_profile not in {"", "sqlite-readonly", "sqlite-approved"}:
        raise SupervisorError("isolated Hermes test memory profile is invalid")
    expected_sync = "1" if memory_profile == "sqlite-approved" else ""
    if memory_sync != expected_sync:
        raise SupervisorError("isolated Hermes test memory approval policy is invalid")
    if tool_profile and memory_profile:
        raise SupervisorError("isolated Hermes test profiles cannot be combined")
    expected = {
        "HOME": "/home/zaur",
        "HERMES_HOME": HERMES_HOME,
        "XDG_STATE_HOME": HERMES_HOME + "/state",
        "ZAUR_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
        "ZAUR_DEFAULT_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
        "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11435/v1",
        "ZAUR_MODEL_NAME": "qwen3.5:4b",
        "ZAUR_MODEL_CONTEXT": "4096",
        "ZAUR_MODEL_MAX_OUTPUT_TOKENS": "768",
        "ZAUR_INFERENCE_PROFILE": "macos-isolated-docker",
        "OLLAMA_NO_CLOUD": "1",
        "PATH": "/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin",
    }
    exact_process_policy = {
        **expected,
        TEST_TOOL_PROFILE_ENV: tool_profile,
        TEST_MEMORY_PROFILE_ENV: memory_profile,
        MEMORY_APPROVAL_SYNC_ENV: expected_sync,
    }
    for key, value in exact_process_policy.items():
        if os.environ.get(key) != value:
            raise SupervisorError("isolated Hermes environment does not match policy")
    # These are process-start-only operator test grants. They are never inferred from
    # session/RPC/model input, and privileged test surfaces cannot be combined.
    if tool_profile:
        expected[TEST_TOOL_PROFILE_ENV] = tool_profile
    if memory_profile:
        expected[TEST_MEMORY_PROFILE_ENV] = memory_profile
    if expected_sync:
        expected[MEMORY_APPROVAL_SYNC_ENV] = expected_sync
    return expected


def _is_supervisor_argv(argv: Sequence[str]) -> bool:
    return len(argv) >= 2 and tuple(argv[-2:]) == (SUPERVISOR_PATH, "run")


def _is_child_argv(argv: Sequence[str]) -> bool:
    if (
        len(argv) != 6
        or tuple(argv[1:3]) != ("-I", "-c")
        or tuple(argv[-2:]) != ("gateway", "run")
        or not argv[0].startswith(HERMES_HOME + "/tools/python-")
        or not argv[0].endswith("/bin/python3")
    ):
        return False
    return argv[3] == HERMES_BOOTSTRAP


def _read_state() -> dict[str, Any] | None:
    try:
        descriptor = os.open(STATE_PATH, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return None
    except OSError:
        raise SupervisorError(
            "gateway identity record cannot be opened safely"
        ) from None
    try:
        info = os.fstat(descriptor)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_size > 4096
        ):
            raise SupervisorError("gateway identity record permissions are unsafe")
        with os.fdopen(descriptor, "r", encoding="utf-8", closefd=False) as stream:
            value = json.load(stream)
    except (OSError, json.JSONDecodeError):
        raise SupervisorError("gateway identity record is invalid") from None
    finally:
        os.close(descriptor)
    if not isinstance(value, dict):
        raise SupervisorError("gateway identity record is invalid")
    return value


def _write_state(value: dict[str, Any]) -> None:
    descriptor, temporary = tempfile.mkstemp(
        prefix=".zaur-gateway-", dir=STATE_PATH.parent
    )
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(value, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, STATE_PATH)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def _remove_state() -> None:
    try:
        STATE_PATH.unlink()
    except FileNotFoundError:
        pass


def run_gateway() -> int:
    try:
        lock_fd = os.open(
            LOCK_PATH, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600
        )
    except OSError:
        raise SupervisorError("gateway supervisor lock is unavailable") from None
    try:
        lock_info = os.fstat(lock_fd)
        if (
            not stat.S_ISREG(lock_info.st_mode)
            or lock_info.st_uid != os.getuid()
            or lock_info.st_mode & 0o077
        ):
            os.close(lock_fd)
            raise SupervisorError("gateway supervisor lock permissions are unsafe")
        os.fchmod(lock_fd, 0o600)
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(lock_fd)
        raise SupervisorError("another gateway supervisor is active") from None

    child: subprocess.Popen[bytes] | None = None
    stopping = False
    state_written = False

    def request_stop(_signum: int, _frame: Any) -> None:
        nonlocal stopping
        stopping = True

    old_term = signal.signal(signal.SIGTERM, request_stop)
    old_int = signal.signal(signal.SIGINT, request_stop)
    try:
        existing = _read_state()
        if existing and _valid_state(existing):
            raise SupervisorError("a verified Hermes gateway is already supervised")
        _remove_state()
        child = subprocess.Popen(
            _child_argv(),
            stdin=subprocess.DEVNULL,
            stdout=None,
            stderr=None,
            close_fds=True,
            start_new_session=True,
            env=_trusted_child_environment(),
        )
        child_start = _process_start(child.pid)
        self_start = _process_start(os.getpid())
        if child_start is None or self_start is None:
            child.terminate()
            child.wait(timeout=2)
            raise SupervisorError("could not establish gateway process identity")
        child_argv = _process_argv(child.pid)
        supervisor_argv = _process_argv(os.getpid())
        if (
            child_argv is None
            or not _is_child_argv(child_argv)
            or supervisor_argv is None
            or not _is_supervisor_argv(supervisor_argv)
        ):
            _stop_child(child, child_start)
            raise SupervisorError(
                "gateway executable identity is outside the pinned runtime"
            )
        _write_state(
            {
                "supervisor_pid": os.getpid(),
                "supervisor_start": self_start,
                "supervisor_argv": list(supervisor_argv),
                "child_pid": child.pid,
                "child_start": child_start,
                "child_argv": list(child_argv),
            }
        )
        state_written = True
        while child.poll() is None and not stopping:
            time.sleep(POLL_INTERVAL_SECONDS)
        if child.poll() is None:
            _stop_child(child, child_start)
        return child.returncode or 0
    finally:
        if state_written:
            _remove_state()
        signal.signal(signal.SIGTERM, old_term)
        signal.signal(signal.SIGINT, old_int)
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def _valid_state(value: dict[str, Any]) -> bool:
    try:
        supervisor_pid = value["supervisor_pid"]
        supervisor_start = value["supervisor_start"]
        supervisor_argv = value["supervisor_argv"]
        child_pid = value["child_pid"]
        child_start = value["child_start"]
        child_argv = value["child_argv"]
    except KeyError:
        return False
    if (
        type(supervisor_pid) is not int
        or type(child_pid) is not int
        or not isinstance(supervisor_start, str)
        or not isinstance(child_start, str)
        or not isinstance(supervisor_argv, list)
        or not isinstance(child_argv, list)
        or not _is_supervisor_argv(supervisor_argv)
        or not _is_child_argv(child_argv)
    ):
        return False
    return _process_matches(
        supervisor_pid, supervisor_start, supervisor_argv
    ) and _process_matches(child_pid, child_start, child_argv)


def _stop_child(child: subprocess.Popen[bytes], start: str) -> None:
    try:
        if _process_start(child.pid) != start:
            raise SupervisorError("Hermes process identity changed; refusing to signal")
        os.kill(child.pid, signal.SIGTERM)
        child.wait(timeout=STOP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        if _process_start(child.pid) != start:
            raise SupervisorError(
                "Hermes process identity changed during shutdown"
            ) from None
        child.kill()
        try:
            child.wait(timeout=2)
        except subprocess.TimeoutExpired:
            raise SupervisorError(
                "Hermes did not stop within the bounded timeout"
            ) from None
    except ProcessLookupError:
        return


def stop_gateway() -> int:
    state = _read_state()
    if state is None:
        return 0
    if not _valid_state(state):
        raise SupervisorError("gateway identity is stale; refusing to signal a process")
    pid = state["supervisor_pid"]
    started = state["supervisor_start"]
    argv = tuple(state["supervisor_argv"])
    if _process_matches(pid, started, argv):
        os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + STOP_TIMEOUT_SECONDS + 2
    while time.monotonic() < deadline:
        if not _process_matches(pid, started, argv):
            return 0
        time.sleep(POLL_INTERVAL_SECONDS)
    raise SupervisorError("gateway supervisor did not stop within the bounded timeout")


def gateway_status() -> int:
    state = _read_state()
    return 0 if state is not None and _valid_state(state) else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "stop", "status", "check-runtime"))
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return run_gateway()
        if args.command == "stop":
            return stop_gateway()
        if args.command == "check-runtime":
            return check_runtime()
        return gateway_status()
    except SupervisorError as error:
        _record_error(str(error))
        print(f"isolated-gateway: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
