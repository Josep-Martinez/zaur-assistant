"""The runtime skill sources remain available without Hermes' promotional docs site."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_promotional_skill_catalog_is_not_a_runtime_requirement():
    assert not (REPO_ROOT / "website").exists()
    assert not (REPO_ROOT / ".github").exists()


def test_runtime_skill_sources_remain_in_the_checkout():
    for root in (REPO_ROOT / "skills", REPO_ROOT / "optional-skills"):
        assert root.is_dir()
        assert any(root.rglob("SKILL.md")), root
