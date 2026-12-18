"""Plugin-catalog admission rules stay in the local repository, not a promotional site."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_BLOCK = re.compile(r"<!-- admission-rules:start[^>]*-->(.*?)<!-- admission-rules:end -->", re.DOTALL)


def test_admission_policy_is_local_and_no_website_mirror_is_required():
    readme = (ROOT / "plugin-catalog" / "README.md").read_text(encoding="utf-8")
    assert _BLOCK.search(readme), "the canonical admission rules must remain in plugin-catalog/README.md"
    assert not (ROOT / "website").exists()
