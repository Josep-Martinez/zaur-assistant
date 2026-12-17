"""ZAUR does not ship Hermes promotional-site or release-publishing workflows."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_engine_has_no_canary_or_download_presentation_workflow():
    assert not (ROOT / ".github").exists()
    assert not (ROOT / "website").exists()
    assert not (ROOT.parent / ".github" / "workflows" / "stable-release.yml").exists()
