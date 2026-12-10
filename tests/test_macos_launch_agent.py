from __future__ import annotations

import importlib.util
from contextlib import redirect_stderr
from io import StringIO
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

MODULE_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "macos" / "write-launch-agent.py"
)
SPEC = importlib.util.spec_from_file_location("zaur_write_launch_agent", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load LaunchAgent writer")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LaunchAgentTests(unittest.TestCase):
    def test_refuses_to_create_unconfined_launch_agent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            error = StringIO()
            launch_agents = home / "Library" / "LaunchAgents"
            with patch.object(Path, "home", return_value=home):
                with redirect_stderr(error):
                    result = MODULE.main(
                        [
                            "--hermes",
                            "/tmp/synthetic/hermes",
                            "--home",
                            "/tmp/synthetic/hermes-home",
                            "--runtime-home",
                            "/tmp/synthetic/runtime-home",
                            "--base-dir",
                            str(home / "ZAUR"),
                            "--model",
                            "qwen3.5:4b",
                        ]
                    )
            self.assertEqual(result, 65)
            self.assertIn("confinement launcher", error.getvalue())
            self.assertFalse(launch_agents.exists())


if __name__ == "__main__":
    unittest.main()
