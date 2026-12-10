from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class GitHubLayoutTests(unittest.TestCase):
    def test_only_the_repository_root_has_a_github_directory(self) -> None:
        found: set[Path] = set()
        for current, directories, _files in os.walk(ROOT, followlinks=False):
            directories[:] = [
                name
                for name in directories
                if name not in {".git", ".venv", "__pycache__", "node_modules"}
            ]
            if ".github" in directories:
                found.add((Path(current) / ".github").resolve())

        self.assertEqual(found, {(ROOT / ".github").resolve()})
        self.assertFalse((ROOT / "engine" / ".github").exists())

    def test_ci_policy_validator_is_kept_in_the_project(self) -> None:
        self.assertTrue((ROOT / "scripts" / "validate_github_policy.py").is_file())
        self.assertTrue((ROOT / ".github" / "workflows" / "quality.yml").is_file())

    def test_ci_policy_validator_accepts_current_reviewed_workflow_pins(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_github_policy.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main()
