"""ZAUR does not ship Hermes' promotional website or its GitHub star counter."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_promotional_site_and_star_counter_are_excluded():
    assert not (REPO_ROOT / "website").exists()
    assert not (REPO_ROOT / "website" / "scripts" / "fetch-plugin-stars.py").exists()
