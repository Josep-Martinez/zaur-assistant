from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HermesInstallWrapperTests(unittest.TestCase):
    def test_partial_install_cleanup_keeps_retryable_dir_when_parent_is_not_writable(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="zaur-install-wrapper-") as temporary:
            temp_root = Path(temporary)
            project = temp_root / "project"
            scripts = project / "scripts"
            source = project / "engine"
            home = temp_root / "home"
            hermes_home = home / "hermes"
            install_parent = temp_root / "protected-parent"
            install_dir = install_parent / "hermes-agent"

            scripts.mkdir(parents=True)
            source.mkdir()
            home.mkdir()
            install_parent.mkdir()
            install_dir.mkdir()

            shutil.copy2(
                ROOT / "scripts/install-hermes.sh", scripts / "install-hermes.sh"
            )
            shutil.copy2(
                ROOT / "scripts/stage_hermes_payload.py",
                scripts / "stage_hermes_payload.py",
            )
            shutil.copy2(ROOT / "versions.env", project / "versions.env")

            for relative, content in {
                "LICENSE": "MIT\n",
                "pyproject.toml": "[project]\nname = 'fixture'\nversion = '0.1.0'\n",
                "uv.lock": "version = 1\n",
                "pm/lock.json": '{"packages": {"python": {"version": "3.14"}}}\n',
                "scripts/install.sh": "#!/usr/bin/env bash\necho expected-fixture-failure >&2\nexit 42\n",
                "scripts/write_install_stamp.py": "pass\n",
                "hermes_cli/_launchers.py": "pass\n",
            }.items():
                path = source / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")

            install_parent.chmod(0o555)
            try:
                result = subprocess.run(
                    [
                        "/bin/bash",
                        str(scripts / "install-hermes.sh"),
                        "--install-dir",
                        str(install_dir),
                        "--hermes-home",
                        str(hermes_home),
                    ],
                    cwd=project,
                    env={**os.environ, "HOME": str(home)},
                    text=True,
                    capture_output=True,
                    check=False,
                )
            finally:
                install_parent.chmod(0o755)

            self.assertEqual(result.returncode, 42, result.stdout + result.stderr)
            self.assertIn("expected-fixture-failure", result.stderr)
            self.assertEqual(list(install_dir.iterdir()), [])
            self.assertNotIn("cannot remove", result.stderr)
            self.assertNotIn("Could not clean", result.stderr)

            # The empty directory can be reused on retry even though its parent cannot be unlinked.
            install_parent.chmod(0o555)
            try:
                retry = subprocess.run(
                    [
                        "/bin/bash",
                        str(scripts / "install-hermes.sh"),
                        "--install-dir",
                        str(install_dir),
                        "--hermes-home",
                        str(hermes_home),
                    ],
                    cwd=project,
                    env={**os.environ, "HOME": str(home)},
                    text=True,
                    capture_output=True,
                    check=False,
                )
            finally:
                install_parent.chmod(0o755)
            self.assertEqual(retry.returncode, 42, retry.stdout + retry.stderr)
            self.assertIn("expected-fixture-failure", retry.stderr)
            self.assertEqual(list(install_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
