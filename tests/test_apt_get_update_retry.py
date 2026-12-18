"""Regression tests for the narrowly scoped Ubuntu APT mirror retry."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "apt-get-update-retry.sh"


class AptUpdateRetryTests(unittest.TestCase):
    def run_helper(
        self, failures: int, failure_kind: str
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory(prefix="zaur-apt-retry-") as temporary:
            temp = Path(temporary)
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            counter = temp / "calls"
            args_file = temp / "args"
            fake_apt = bin_dir / "apt-get"
            fake_apt.write_text(
                "#!/usr/bin/env bash\n"
                "set -eu\n"
                f"counter={str(counter)!r}\n"
                f"args_file={str(args_file)!r}\n"
                'printf \'%s\\n\' "$@" >"$args_file"\n'
                "count=0\n"
                '[[ ! -f "$counter" ]] || count=$(<"$counter")\n'
                "count=$((count + 1))\n"
                'printf \'%s\' "$count" >"$counter"\n'
                f"if (( count <= {failures} )); then\n"
                f"  printf '%s\\n' {failure_kind!r} >&2\n"
                "  exit 100\n"
                "fi\n"
                "printf '%s\\n' 'APT update succeeded'\n",
                encoding="utf-8",
            )
            fake_apt.chmod(0o755)
            fake_sleep = bin_dir / "sleep"
            fake_sleep.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            fake_sleep.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            result = subprocess.run(
                ["bash", str(HELPER)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            result.calls = int(counter.read_text(encoding="utf-8"))  # type: ignore[attr-defined]
            result.apt_args = args_file.read_text(encoding="utf-8").splitlines()  # type: ignore[attr-defined]
            return result

    def test_retries_only_transient_mirror_sync_then_succeeds(self) -> None:
        transient = (
            "File has unexpected size (1695434 != 1695420). Mirror sync in progress?"
        )
        result = self.run_helper(1, transient)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.calls, 2)  # type: ignore[attr-defined]
        self.assertEqual(
            result.apt_args,
            ["update", "-o", "Acquire::Retries=2"],  # type: ignore[attr-defined]
        )
        self.assertIn("APT update succeeded", result.stdout)

    def test_permanent_error_fails_without_retry(self) -> None:
        result = self.run_helper(3, "404 Not Found")
        self.assertEqual(result.returncode, 100)
        self.assertEqual(result.calls, 1)  # type: ignore[attr-defined]
        self.assertIn("non-retryable", result.stderr)

    def test_transient_error_stops_after_three_attempts(self) -> None:
        transient = (
            "File has unexpected size (1695434 != 1695420). Mirror sync in progress?"
        )
        result = self.run_helper(4, transient)
        self.assertEqual(result.returncode, 100)
        self.assertEqual(result.calls, 3)  # type: ignore[attr-defined]
        self.assertIn("after 3 attempts", result.stderr)


if __name__ == "__main__":
    unittest.main()
