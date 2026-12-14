#!/usr/bin/env python3
"""Validate the synthetic Hermes runtime state needed by ZAUR's container image."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path, PurePosixPath
from typing import Any


class RuntimeArtifactError(RuntimeError):
    """The image or its seeded HERMES_HOME is missing a pinned runtime artifact."""


def _read_object(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise RuntimeArtifactError(f"{label} is missing or invalid: {path}") from exc
    if not isinstance(value, dict):
        raise RuntimeArtifactError(f"{label} must be a JSON object: {path}")
    return value


def _safe_store_entry(store: Path, value: object, label: str) -> Path:
    if not isinstance(value, str) or not value or "\\" in value:
        raise RuntimeArtifactError(f"{label} has an invalid store entry")
    relative = PurePosixPath(value)
    if relative.is_absolute() or any(
        part in {"", ".", ".."} for part in relative.parts
    ):
        raise RuntimeArtifactError(f"{label} has an unsafe store entry")
    entry = (store / Path(*relative.parts)).resolve()
    if not entry.is_relative_to(store.resolve()) or not entry.is_dir():
        raise RuntimeArtifactError(
            f"{label} store entry is missing or escapes the pinned store"
        )
    return entry


def _require_executable(path: Path, label: str) -> None:
    try:
        mode = path.stat().st_mode
    except OSError as exc:
        raise RuntimeArtifactError(f"{label} is missing: {path}") from exc
    if not stat.S_ISREG(mode) or not os.access(path, os.X_OK):
        raise RuntimeArtifactError(f"{label} is not an executable file: {path}")


def validate_runtime_artifacts(
    home: Path,
    install_root: Path,
    user_launcher: Path,
    *,
    runtime_profile: str = "hermes",
) -> int:
    """Check launchers, every active tool-store entry, and the selected app venv."""
    home = home.resolve()
    install_root = install_root.resolve()
    store = home / "tools"
    store_facts = _read_object(store / "facts.json", "Hermes tool-store facts")
    packages = store_facts.get("packages")
    if not isinstance(packages, dict):
        raise RuntimeArtifactError("Hermes tool-store facts have no package inventory")
    python_fact = packages.get("python")
    if not isinstance(python_fact, dict):
        raise RuntimeArtifactError("Hermes tool-store facts do not select Python")
    if runtime_profile not in {"hermes", "zaur-locked"}:
        raise RuntimeArtifactError("runtime profile is unsupported")
    if runtime_profile == "zaur-locked":
        forbidden = {"node", "npm", "pnpm", "uv"}.intersection(packages)
        if forbidden:
            raise RuntimeArtifactError(
                f"ZAUR locked runtime contains forbidden toolchain facts: {', '.join(sorted(forbidden))}"
            )
        leftovers = sorted(
            child.name
            for child in store.iterdir()
            if child.name.lower() in {"node", "npm", "pnpm"}
            or child.name.lower().startswith(("node-", "npm-", "pnpm-"))
            or (
                child.name.lower().startswith("uv-")
                and child.name.lower() != "uv-bootstrap-python"
            )
        )
        if leftovers:
            raise RuntimeArtifactError(
                f"ZAUR locked runtime contains untracked toolchain artifacts: {', '.join(leftovers)}"
            )
        python_root = _safe_store_entry(store, python_fact.get("entry"), "Python")
        python_roots = [python_root]
        bootstrap_root = store / "uv-bootstrap-python"
        if bootstrap_root.exists():
            if bootstrap_root.is_symlink() or not bootstrap_root.is_dir():
                raise RuntimeArtifactError("uv bootstrap Python root is unsafe")
            for candidate in bootstrap_root.iterdir():
                if candidate.is_symlink():
                    resolved = candidate.resolve()
                    if not resolved.is_relative_to(bootstrap_root.resolve()):
                        raise RuntimeArtifactError(
                            "uv bootstrap Python symlink escapes the tool store"
                        )
                elif candidate.is_dir() and candidate.name.startswith("cpython-"):
                    python_roots.append(candidate)
        if any(
            (version_dir / "ensurepip").exists()
            or (version_dir / "site-packages" / "pip").exists()
            or any((version_dir / "site-packages").glob("pip-*.dist-info"))
            for root in python_roots
            for version_dir in (root / "lib").glob("python*")
        ) or any(any((root / "bin").glob("pip*")) for root in python_roots):
            raise RuntimeArtifactError(
                "ZAUR locked runtime contains installer-only pip artifacts"
            )

    python_entry = _safe_store_entry(store, python_fact.get("entry"), "Python")
    _require_executable(python_entry / "bin" / "python3", "pinned Hermes Python")

    # Validate all active entries, including optional pinned tools such as Node, while
    # leaving package selection to the installed facts rather than assuming a tool is enabled.
    active_entries = 0
    for name, fact in packages.items():
        if not isinstance(fact, dict) or "entry" not in fact:
            continue
        _safe_store_entry(store, fact.get("entry"), f"{name!r}")
        active_entries += 1

    install_key = hashlib.sha256(str(install_root).encode("utf-8")).hexdigest()[:16]
    state = home / "installs" / install_key
    state_facts = _read_object(state / "facts.json", "Hermes install-state facts")
    state_packages = state_facts.get("packages")
    venv_fact = state_packages.get("venv") if isinstance(state_packages, dict) else None
    environment_value = (
        venv_fact.get("environment") if isinstance(venv_fact, dict) else None
    )
    if not isinstance(environment_value, str) or not environment_value:
        raise RuntimeArtifactError(
            "Hermes install-state facts do not select a Python environment"
        )
    environment = Path(environment_value).resolve()
    generations = (state / "environments").resolve()
    if (
        not environment.is_relative_to(generations)
        or not (environment / "pyvenv.cfg").is_file()
    ):
        raise RuntimeArtifactError(
            "the selected Hermes Python environment is missing or outside install state"
        )
    _require_executable(environment / "bin" / "python", "selected Hermes venv Python")

    pm_runtime_root = state / "pm-runtime"
    selected_pm_runtime = pm_runtime_root / "selected.json"
    if selected_pm_runtime.exists():
        pm_selection = _read_object(selected_pm_runtime, "Hermes PM runtime selection")
        generation_value = pm_selection.get("generation")
        if (
            not isinstance(generation_value, str)
            or not generation_value
            or "\\" in generation_value
        ):
            raise RuntimeArtifactError(
                "Hermes PM runtime selection has an invalid generation"
            )
        generation_relative = PurePosixPath(generation_value)
        if generation_relative.is_absolute() or any(
            part in {"", ".", ".."} for part in generation_relative.parts
        ):
            raise RuntimeArtifactError(
                "Hermes PM runtime selection has an unsafe generation"
            )
        pm_generation = (pm_runtime_root / Path(*generation_relative.parts)).resolve()
        if not pm_generation.is_relative_to(pm_runtime_root.resolve()):
            raise RuntimeArtifactError(
                "Hermes PM runtime generation escapes install state"
            )
        if not (pm_generation / "pm-runtime.json").is_file():
            raise RuntimeArtifactError("selected Hermes PM runtime marker is missing")
        _require_executable(
            pm_generation / "bin" / "python", "selected Hermes PM runtime Python"
        )

    required_files = (
        install_root / ".zaur-vendor.json",
        install_root / "zaur-runtime-payload.json",
        install_root / "install-stamp.json",
        install_root / ".hermes" / "bin" / "hermes",
        user_launcher,
    )
    for path in required_files:
        _require_executable(
            path, "Hermes launcher"
        ) if path.name == "hermes" else _require_regular_file(path)

    return active_entries


def _require_regular_file(path: Path) -> None:
    try:
        mode = path.stat().st_mode
    except OSError as exc:
        raise RuntimeArtifactError(
            f"required Hermes install metadata is missing: {path}"
        ) from exc
    if not stat.S_ISREG(mode):
        raise RuntimeArtifactError(
            f"required Hermes install metadata is not a regular file: {path}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--home",
        type=Path,
        default=Path(os.environ.get("HERMES_HOME", "/var/lib/zaur/hermes")),
    )
    parser.add_argument("--install-root", type=Path, default=Path("/opt/hermes-agent"))
    parser.add_argument(
        "--user-launcher", type=Path, default=Path("/home/zaur/.local/bin/hermes")
    )
    parser.add_argument(
        "--runtime-profile", choices=("hermes", "zaur-locked"), default="hermes"
    )
    args = parser.parse_args()
    try:
        count = validate_runtime_artifacts(
            args.home,
            args.install_root,
            args.user_launcher,
            runtime_profile=args.runtime_profile,
        )
    except RuntimeArtifactError as exc:
        print(f"Hermes runtime artifact check failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Hermes runtime artifacts verified: Python, prebuilt venv, launchers, and {count} active tool entries."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
