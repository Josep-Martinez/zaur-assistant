"""ZAUR must not ship Hermes desktop signing or canary publication workflows."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_engine_has_no_release_publisher_workflow_or_website():
    assert not (ROOT / ".github").exists()
    assert not (ROOT / "website").exists()
    root_workflows = ROOT.parent / ".github" / "workflows"
    assert (root_workflows / "quality.yml").is_file()
    assert not (root_workflows / "desktop-bundled-release.yml").exists()
    assert not (root_workflows / "stable-release.yml").exists()
