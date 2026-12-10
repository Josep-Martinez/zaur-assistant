from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = PROJECT_ROOT / "install.sh"


class MacosInstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.base = self.root / "zaur-home"
        self.launchctl_marker = self.root / "launchctl-called"

    def fake_command(self, name: str, body: str) -> Path:
        command = self.bin / name
        command.write_text("#!/bin/sh\n" + body)
        command.chmod(0o755)
        return command

    def environment(self) -> dict[str, str]:
        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{self.bin}{os.pathsep}{env.get('PATH', '/usr/bin:/bin')}",
                "ZAUR_HOME": str(self.base),
            }
        )
        return env

    def test_enable_launchd_refuses_before_creating_state_or_starting_service(
        self,
    ) -> None:
        self.fake_command(
            "uname",
            'case "$1" in -s) printf "Darwin\\n" ;; -m) printf "arm64\\n" ;; esac\n',
        )
        self.fake_command(
            "launchctl",
            f"touch '{self.launchctl_marker}'\nexit 0\n",
        )
        result = subprocess.run(
            ["/bin/bash", str(INSTALLER), "--enable-launchd"],
            env=self.environment(),
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 17)
        self.assertIn(
            "disabled until ZAUR has a tested macOS confinement launcher", result.stderr
        )
        self.assertFalse(self.base.exists())
        self.assertFalse(self.launchctl_marker.exists())

    def test_dry_run_without_launchd_remains_available(self) -> None:
        self.fake_command(
            "uname",
            'case "$1" in -s) printf "Darwin\\n" ;; -m) printf "arm64\\n" ;; esac\n',
        )
        self.fake_command("sw_vers", 'printf "27.2.1\\n"\n')
        self.fake_command("launchctl", f"touch '{self.launchctl_marker}'\nexit 0\n")
        result = subprocess.run(
            ["/bin/bash", str(INSTALLER), "--dry-run"],
            env=self.environment(),
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Planned user-local Hermes", result.stdout)
        self.assertFalse(self.base.exists())
        self.assertFalse(self.launchctl_marker.exists())


if __name__ == "__main__":
    unittest.main()
