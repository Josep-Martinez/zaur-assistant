#!/usr/bin/env python3
"""Remove Hermes build-only JavaScript toolchains from the locked ZAUR image."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path, PurePosixPath


_LOCKED_REMOVALS = frozenset({"node", "npm", "pnpm"})


def prune_locked_runtime(home: Path) -> list[str]:
    home = home.resolve(strict=True)
    tools = home / "tools"
    if tools.is_symlink() or not tools.is_dir():
        raise ValueError("Hermes tool store is missing or unsafe")
    facts_path = tools / "facts.json"
    if facts_path.is_symlink() or not facts_path.is_file():
        raise ValueError("Hermes tool-store facts are missing or unsafe")
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    packages = facts.get("packages") if isinstance(facts, dict) else None
    if not isinstance(packages, dict) or not isinstance(packages.get("python"), dict):
        raise ValueError("Hermes tool-store facts do not contain the Python runtime")

    removed_entries: set[str] = set()
    for package in _LOCKED_REMOVALS:
        fact = packages.pop(package, None)
        if fact is None:
            continue
        entry_value = fact.get("entry") if isinstance(fact, dict) else None
        if not isinstance(entry_value, str) or not entry_value:
            raise ValueError(f"{package} tool-store entry is invalid")
        relative = PurePosixPath(entry_value)
        if relative.is_absolute() or any(
            part in {"", ".", ".."} for part in relative.parts
        ):
            raise ValueError(f"{package} tool-store entry is unsafe")
        entry = tools.joinpath(*relative.parts)
        if entry.is_symlink():
            entry.unlink()
        elif entry.exists():
            resolved = entry.resolve(strict=True)
            if (
                not resolved.is_relative_to(tools.resolve(strict=True))
                or not entry.is_dir()
            ):
                raise ValueError(f"{package} tool-store entry escapes the store")
            shutil.rmtree(entry)
        removed_entries.add(entry.name)

    # Hermes takes short-lived coordination locks while reading the pinned venv.
    # Keep executable state in the image but redirect only those mutable files to
    # the explicit HERMES_HOME volume. This avoids making a Python environment
    # or tool binaries writable merely to accommodate lock creation.
    installs = home / "installs"
    if installs.is_symlink() or not installs.is_dir():
        raise ValueError("Hermes install state is missing or unsafe")
    for install in installs.iterdir():
        if not install.is_dir() or install.is_symlink():
            raise ValueError("Hermes install-state entry is not a real directory")
        if len(install.name) != 16 or any(
            c not in "0123456789abcdef" for c in install.name
        ):
            raise ValueError("Hermes install-state directory has an invalid key")
        for name in ("locks", "leases"):
            mutable_path = install / name
            if mutable_path.is_symlink():
                raise ValueError(f"Hermes {name} state is already linked")
            if mutable_path.exists():
                if not mutable_path.is_dir():
                    raise ValueError(f"Hermes {name} state is not a directory")
                shutil.rmtree(mutable_path)
            mutable_path.symlink_to(
                f"/var/lib/zaur/hermes/runtime-state/installs/{install.name}/{name}"
            )
        pm_runtime = install / "pm-runtime"
        if pm_runtime.is_symlink() or not pm_runtime.is_dir():
            raise ValueError("Hermes PM runtime state is missing or unsafe")
        prepare_lock = pm_runtime / ".prepare.lock"
        if prepare_lock.is_symlink():
            raise ValueError("Hermes PM prepare lock is already linked")
        if prepare_lock.exists():
            if not prepare_lock.is_file():
                raise ValueError("Hermes PM prepare lock is not a regular file")
            prepare_lock.unlink()
        prepare_lock.symlink_to(
            f"/var/lib/zaur/hermes/runtime-state/installs/{install.name}/pm-runtime-prepare.lock"
        )

    leftovers = [
        child
        for child in tools.iterdir()
        if child.name.lower() in _LOCKED_REMOVALS
        or child.name.lower().startswith(("node-", "npm-", "pnpm-"))
    ]
    if leftovers:
        raise ValueError(
            "untracked JavaScript toolchain artifacts remain in the Hermes tool store"
        )

    mode = stat.S_IMODE(facts_path.stat().st_mode)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".facts-", dir=tools)
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(facts, stream, ensure_ascii=False, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, facts_path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return sorted(removed_entries)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path("/var/lib/zaur/hermes"))
    parser.add_argument("--profile", choices=("zaur-locked",), required=True)
    args = parser.parse_args()
    removed = prune_locked_runtime(args.home)
    print(
        f"Pruned ZAUR runtime toolchains: {', '.join(removed) if removed else 'none present'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
