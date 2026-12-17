"""The vendor checkout must not reintroduce Hermes CI workflow ownership."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_vendored_engine_does_not_own_ci_workflows():
    # ZAUR deliberately keeps the sole workflow tree at the repository root.
    assert not (ROOT / ".github").exists()
    project_root = ROOT.parent
    workflows = list((project_root / ".github" / "workflows").glob("*.yml"))
    assert workflows, "ZAUR root CI workflow is missing"
    assert not any(path.name in {"repo-guards.yml", "lint.yml"} for path in workflows)
