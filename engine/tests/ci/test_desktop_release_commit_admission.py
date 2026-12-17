"""ZAUR does not run Hermes desktop-release commit admission workflows."""

from pathlib import Path

from scripts.releases.commit_build import receipt_tag

ROOT = Path(__file__).resolve().parents[2]


def test_zaur_does_not_ship_hermes_desktop_release_workflow():
    assert not (ROOT / ".github").exists()
    assert not (ROOT / "website").exists()
    assert not (
        ROOT.parent / ".github" / "workflows" / "desktop-bundled-release.yml"
    ).exists()


def test_commit_receipt_tags_are_bound_to_run_identity():
    created_at = "2026-09-22T01:23:45Z"
    assert (
        receipt_tag("commit", "0.0.0", created_at, "123")
        == "v0.0.0+commit.20260922T012345Z.123"
    )
    assert receipt_tag("commit", "0.0.0", created_at, "124") != receipt_tag(
        "commit", "0.0.0", created_at, "123"
    )
