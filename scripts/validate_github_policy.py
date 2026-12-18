#!/usr/bin/env python3
"""Check ZAUR's root-only GitHub Actions policy without third-party modules."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
EXPECTED_ACTIONS = {
    "actions/checkout": ("3d3c42e5aac5ba805825da76410c181273ba90b1", "v7.0.1"),
    "actions/setup-python": ("6d4fd22b20465ccc0f7354476588e8df7c9ca0e0", "v7.1.0"),
    "astral-sh/setup-uv": ("36300bab3f61b84e19f32b6bd26b7897f3c7e951", "v10.4.2"),
    "docker/setup-buildx-action": (
        "f87e5991a6d7451dcb8d9637bfbc97413f497069",
        "v4.4.1",
    ),
    "docker/setup-qemu-action": ("99012661954931238ded8c8b007157a8430204e1", "v4.4.0"),
}
USES_RE = re.compile(r"^\s*uses:\s*(\S+?)(?:\s+#\s*(\S+))?\s*$")
JOB_RE = re.compile(
    r"^  ([a-z0-9_-]+):\s*\n(.*?)(?=^  [a-z0-9_-]+:\s*$|\Z)",
    re.MULTILINE | re.DOTALL,
)
WRITE_PERMISSION_RE = re.compile(
    r"(?m)^\s+[a-z][a-z0-9_-]*:\s*write\s*$", re.IGNORECASE
)
FORBIDDEN_WORKFLOW_PATTERNS = (
    "pull_request_target:",
    "workflow_run:",
    "${{ secrets.",
    "pull-requests: write",
    "contents: write",
    "actions: write",
    "packages: write",
    "security-events: write",
    "id-token: write",
    "permissions: write-all",
    "docker/login-action",
    "docker push",
    "gh release",
    "self-hosted",
)


def github_directories() -> list[Path]:
    found: list[Path] = []
    for current, directories, _files in os.walk(ROOT, followlinks=False):
        directories[:] = [
            name
            for name in directories
            if name not in {".git", ".venv", "__pycache__", "node_modules"}
        ]
        if ".github" in directories:
            found.append(Path(current) / ".github")
    return found


def main() -> int:
    failures: list[str] = []
    expected_root = ROOT / ".github"
    actual_dirs = {path.resolve() for path in github_directories()}
    if actual_dirs != {expected_root.resolve()}:
        shown = (
            ", ".join(str(path.relative_to(ROOT)) for path in sorted(actual_dirs))
            or "none"
        )
        failures.append(f"expected only root .github/, found: {shown}")
    if (ROOT / "engine" / ".github").exists():
        failures.append("engine/.github/ must not be reintroduced")

    workflow_files = sorted((*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")))
    if not workflow_files:
        failures.append("no workflow files found under root .github/workflows/")

    for path in workflow_files:
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        for forbidden in FORBIDDEN_WORKFLOW_PATTERNS:
            if forbidden.lower() in lowered:
                failures.append(
                    f"{path.relative_to(ROOT)} contains forbidden policy token {forbidden!r}"
                )
        if not re.search(r"(?m)^permissions:\s*\n\s+contents:\s*read\s*$", text):
            failures.append(
                f"{path.relative_to(ROOT)} must default to permissions: contents: read"
            )
        if WRITE_PERMISSION_RE.search(text):
            failures.append(f"{path.relative_to(ROOT)} grants a write permission")
        if "cancel-in-progress: true" not in text:
            failures.append(f"{path.relative_to(ROOT)} must cancel superseded runs")

        jobs_text = text.split("\njobs:\n", 1)[-1]
        for job_name, job_body in JOB_RE.findall(jobs_text):
            if not re.search(r"(?m)^\s+timeout-minutes:\s*[1-9][0-9]*\s*$", job_body):
                failures.append(
                    f"{path.relative_to(ROOT)} job {job_name!r} has no timeout-minutes"
                )
            if re.search(r"(?m)^\s+services:\s*$", job_body):
                failures.append(
                    f"{path.relative_to(ROOT)} job {job_name!r} declares external services"
                )

        for line_number, line in enumerate(text.splitlines(), start=1):
            match = USES_RE.match(line)
            if not match:
                continue
            ref, version = match.groups()
            if "@" not in ref:
                failures.append(
                    f"{path.relative_to(ROOT)}:{line_number} action is not pinned to a SHA"
                )
                continue
            repository, sha = ref.rsplit("@", 1)
            expected = EXPECTED_ACTIONS.get(repository)
            if expected is None:
                failures.append(
                    f"{path.relative_to(ROOT)}:{line_number} action {repository!r} is not approved"
                )
                continue
            expected_sha, expected_version = expected
            if sha != expected_sha or not re.fullmatch(r"[0-9a-f]{40}", sha):
                failures.append(
                    f"{path.relative_to(ROOT)}:{line_number} action SHA is not the reviewed pin"
                )
            if version != expected_version:
                failures.append(
                    f"{path.relative_to(ROOT)}:{line_number} expected version comment {expected_version!r}"
                )

    required = {
        "actions/checkout",
        "actions/setup-python",
        "astral-sh/setup-uv",
        "docker/setup-buildx-action",
        "docker/setup-qemu-action",
    }
    found_actions: set[str] = set()
    for path in workflow_files:
        for line in path.read_text(encoding="utf-8").splitlines():
            match = USES_RE.match(line)
            if match and "@" in match.group(1):
                found_actions.add(match.group(1).rsplit("@", 1)[0])
    if found_actions != required:
        failures.append(
            "workflow action set differs from reviewed pins: "
            f"missing={sorted(required - found_actions)}, extra={sorted(found_actions - required)}"
        )

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print(
        "GitHub policy passed: one root .github/, reviewed action SHAs, read-only permissions, hosted runners and bounded jobs."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
