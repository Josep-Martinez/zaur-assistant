"""ZAUR does not ship Hermes dashboard migration documentation."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_zaur_docs_do_not_depend_on_removed_hermes_website():
    assert not (ROOT / "website").exists()
    assert (ROOT.parent / "docs" / "architecture.md").is_file()
