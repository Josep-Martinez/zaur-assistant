#!/usr/bin/env python3
"""Remove build/install-only tooling from the locked ZAUR runtime payload."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path, PurePosixPath


_LOCKED_REMOVALS = frozenset({"node", "npm", "pnpm", "uv"})


def _strip_pip_payload(python_root: Path, store_root: Path) -> None:
    python_root = python_root.resolve(strict=True)
    if not python_root.is_relative_to(store_root.resolve(strict=True)):
        raise ValueError("Python tool-store entry escapes the store")
    for version_dir in (python_root / "lib").glob("python*"):
        if version_dir.is_symlink() or not version_dir.is_dir():
            raise ValueError("Python library directory is unsafe")
        for candidate in (
            version_dir / "ensurepip",
            version_dir / "site-packages" / "pip",
        ):
            if candidate.is_symlink():
                candidate.unlink()
            elif candidate.is_dir():
                shutil.rmtree(candidate)
            elif candidate.exists():
                raise ValueError("Python installer payload is not a directory")
        site_packages = version_dir / "site-packages"
        if site_packages.is_dir() and not site_packages.is_symlink():
            for candidate in site_packages.glob("pip-*.dist-info"):
                if candidate.is_symlink() or not candidate.is_dir():
                    raise ValueError("Python pip metadata is unsafe")
                shutil.rmtree(candidate)
    bin_dir = python_root / "bin"
    if bin_dir.is_dir() and not bin_dir.is_symlink():
        for candidate in bin_dir.glob("pip*"):
            if candidate.is_symlink() or candidate.is_file():
                candidate.unlink()
            else:
                raise ValueError("Python pip launcher is unsafe")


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

    # ZAUR's locked gateway cannot install packages or invoke arbitrary CLI tools.
    # Preserve the bootstrap interpreter because Hermes' sealed PM venv references
    # it, while removing its unused installer payloads from the shipped runtime.
    bootstrap_python = tools / "uv-bootstrap-python"
    if bootstrap_python.is_symlink():
        raise ValueError("uv bootstrap Python root must not be a symlink")
    if bootstrap_python.exists() and not bootstrap_python.is_dir():
        raise ValueError("uv bootstrap Python root is not a directory")

    python_fact = packages["python"]
    python_entry_value = python_fact.get("entry")
    if not isinstance(python_entry_value, str) or not python_entry_value:
        raise ValueError("Python tool-store entry is invalid")
    python_relative = PurePosixPath(python_entry_value)
    if python_relative.is_absolute() or any(
        part in {"", ".", ".."} for part in python_relative.parts
    ):
        raise ValueError("Python tool-store entry is unsafe")
    python_entry = tools.joinpath(*python_relative.parts)
    if python_entry.is_symlink() or not python_entry.is_dir():
        raise ValueError("Python tool-store entry is missing or unsafe")
    python_root = python_entry.resolve(strict=True)
    _strip_pip_payload(python_root, tools)
    if bootstrap_python.is_dir() and not bootstrap_python.is_symlink():
        for candidate in bootstrap_python.iterdir():
            if candidate.is_symlink():
                resolved = candidate.resolve(strict=True)
                if not resolved.is_relative_to(bootstrap_python.resolve(strict=True)):
                    raise ValueError(
                        "uv bootstrap Python symlink escapes the tool store"
                    )
                continue
            if candidate.is_dir() and candidate.name.startswith("cpython-"):
                _strip_pip_payload(candidate, bootstrap_python)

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
        or (
            child.name.lower().startswith("uv-")
            and child.name.lower() != "uv-bootstrap-python"
        )
    ]
    if leftovers:
        raise ValueError(
            "untracked build/install toolchain artifacts remain in the Hermes tool store"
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
