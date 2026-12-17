"""Hermes' vendored tests never restore a second copy of CI configuration."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_only_the_zaur_root_owns_github_workflows():
    zaur_root = ROOT.parent
    workflows = zaur_root / ".github" / "workflows"
    assert workflows.is_dir()
    assert not (ROOT / ".github").exists()
