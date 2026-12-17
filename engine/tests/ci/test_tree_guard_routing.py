"""ZAUR CI owns workflow routing at the repository root, not in the Hermes vendor tree."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_engine_does_not_route_changes_through_upstream_ci():
    assert not (ROOT / ".github").exists()
    root_workflows = ROOT.parent / ".github" / "workflows"
    assert (root_workflows / "quality.yml").is_file()
    assert not (root_workflows / "ci.yaml").exists()
