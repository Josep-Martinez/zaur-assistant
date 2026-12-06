#!/usr/bin/env python3
"""Write a per-user launchd agent for the local Hermes gateway."""

from __future__ import annotations

import argparse
import os
import plistlib
import secrets
import stat
from pathlib import Path


def build_document(
    hermes: str, home: Path, runtime_home: Path, base_dir: Path, model: str
) -> bytes:
    document = {
        "Label": "com.zaur.hermes",
        "ProgramArguments": [hermes, "gateway", "run"],
        "RunAtLoad": False,
        "KeepAlive": False,
        "WorkingDirectory": str(base_dir),
        "EnvironmentVariables": {
            "HOME": str(runtime_home),
            "HERMES_HOME": str(home),
            "ZAUR_CONFIG_FILE": str(base_dir / "config" / "config.yaml"),
            "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
            "ZAUR_MODEL_NAME": model,
            "PATH": f"{runtime_home / '.local' / 'bin'}:/usr/local/bin:/usr/bin:/bin",
        },
        "StandardOutPath": str(base_dir / "logs" / "hermes-gateway.log"),
        "StandardErrorPath": str(base_dir / "logs" / "hermes-gateway-error.log"),
        "Umask": 63,
    }
    return plistlib.dumps(document, fmt=plistlib.FMT_XML, sort_keys=True)


def write_launch_agent(launch_agents: Path, content: bytes) -> Path:
    launch_agents.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = launch_agents / "com.zaur.hermes.plist"
    temporary = launch_agents / f".com.zaur.hermes.{secrets.token_hex(8)}.tmp"
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
        try:
            os.link(temporary, target, follow_symlinks=False)
        except FileExistsError:
            info = target.lstat()
            if not stat.S_ISREG(info.st_mode) or target.read_bytes() != content:
                raise RuntimeError(
                    "existing LaunchAgent differs or is not a regular file; preserving it"
                )
        return target
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hermes", required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--runtime-home", required=True)
    parser.add_argument("--base-dir", required=True)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()

    home = Path(args.home)
    runtime_home = Path(args.runtime_home)
    base_dir = Path(args.base_dir)
    logs = base_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    launch_agents = Path.home() / "Library" / "LaunchAgents"
    content = build_document(
        args.hermes,
        home,
        runtime_home,
        base_dir,
        args.model,
    )
    try:
        target = write_launch_agent(launch_agents, content)
    except (OSError, RuntimeError) as error:
        raise SystemExit(str(error)) from error
    print(f"LaunchAgent configured: {target}")
    print("It is not enabled at login; use zaur macos start to start it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
