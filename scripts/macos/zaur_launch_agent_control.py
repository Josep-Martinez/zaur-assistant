#!/usr/bin/env python3
"""Bounded, fail-closed control of ZAUR's exact per-user LaunchAgent."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
import os
import subprocess
import sys
import time


SERVICE_LABEL = "com.zaur.hermes"
LAUNCHCTL = "/bin/launchctl"
COMMAND_TIMEOUT_SECONDS = 3.0
STOP_TIMEOUT_SECONDS = 8.0
POLL_INTERVAL_SECONDS = 0.2


class LaunchAgentControlError(Exception):
    """Safe user-facing error for the managed ZAUR LaunchAgent."""


Runner = Callable[..., subprocess.CompletedProcess[str]]


def _not_loaded(result: subprocess.CompletedProcess[str], uid: int) -> bool:
    """Recognize only launchctl's observed missing-service result for this label."""
    if result.returncode != 113:
        return False
    expected = f'Could not find service "{SERVICE_LABEL}" in domain for user gui: {uid}'
    lines = (result.stdout + result.stderr).splitlines()
    return lines == ["Bad request.", expected]


def _inspect(
    label: str,
    uid: int,
    *,
    run: Runner,
) -> bool:
    try:
        result = run(
            [LAUNCHCTL, "print", label],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LaunchAgentControlError(
            f"could not inspect the ZAUR LaunchAgent ({type(error).__name__})"
        ) from None
    if result.returncode == 0:
        return True
    if _not_loaded(result, uid):
        return False
    raise LaunchAgentControlError(
        f"launchctl could not inspect the ZAUR LaunchAgent (exit {result.returncode})"
    )


def stop_launch_agent(
    *,
    uid: int | None = None,
    run: Runner = subprocess.run,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    timeout_seconds: float = STOP_TIMEOUT_SECONDS,
) -> str:
    """Unload only ZAUR's fixed LaunchAgent; never signal an unverified process.

    A gateway started manually is outside launchd's identity boundary and is not
    touched. LaunchAgent creation and start remain disabled until confinement is
    available, but this keeps stop safe for an already-registered managed job.
    """
    selected_uid = os.getuid() if uid is None else uid
    if selected_uid < 0:
        raise LaunchAgentControlError("invalid user id for the ZAUR LaunchAgent")
    label = f"gui/{selected_uid}/{SERVICE_LABEL}"

    if not _inspect(label, selected_uid, run=run):
        raise LaunchAgentControlError(
            "no managed ZAUR LaunchAgent is loaded; stop cannot verify whether a manually "
            "started gateway is running, so it was not touched; inspect the runtime and "
            "stop it through its verified owner"
        )

    try:
        result = run(
            [LAUNCHCTL, "bootout", label],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LaunchAgentControlError(
            f"could not request ZAUR LaunchAgent shutdown ({type(error).__name__})"
        ) from None

    if result.returncode != 0 and not _not_loaded(
        _probe_after_bootout(label, run=run), selected_uid
    ):
        raise LaunchAgentControlError(
            f"launchctl bootout failed for ZAUR LaunchAgent (exit {result.returncode})"
        )

    deadline = monotonic() + max(timeout_seconds, 0.0)
    while True:
        if not _inspect(label, selected_uid, run=run):
            return (
                "ZAUR LaunchAgent unloaded. Manually started gateways were not touched."
            )
        if monotonic() >= deadline:
            raise LaunchAgentControlError(
                "timed out waiting for the ZAUR LaunchAgent to unload; no process was signalled"
            )
        sleep(min(POLL_INTERVAL_SECONDS, max(deadline - monotonic(), 0.0)))


def _probe_after_bootout(
    label: str,
    *,
    run: Runner,
) -> subprocess.CompletedProcess[str]:
    """Return launchctl's bootout result for race-safe missing-service checks."""
    try:
        return run(
            [LAUNCHCTL, "print", label],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LaunchAgentControlError(
            f"could not verify ZAUR shutdown ({type(error).__name__})"
        ) from None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("stop",))
    args = parser.parse_args(argv)
    if args.command == "stop":
        try:
            print(stop_launch_agent())
        except LaunchAgentControlError as error:
            print(f"zaur-stop: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
