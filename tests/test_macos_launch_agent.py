from __future__ import annotations

import importlib.util
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "macos" / "write-launch-agent.py"
)
SPEC = importlib.util.spec_from_file_location("zaur_write_launch_agent", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("could not load LaunchAgent writer")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
build_document = MODULE.build_document
write_launch_agent = MODULE.write_launch_agent


class LaunchAgentTests(unittest.TestCase):
    def content(self) -> bytes:
        runtime_home = Path("/Users/test/Library/Application Support/ZAUR/runtime-home")
        return build_document(
            str(runtime_home / ".local" / "bin" / "hermes"),
            Path("/Users/test/Library/Application Support/ZAUR/hermes"),
            runtime_home,
            Path("/Users/test/Library/Application Support/ZAUR"),
            "synthetic-model",
        )

    def test_builds_loopback_only_user_agent_without_autostart(self) -> None:
        document = plistlib.loads(self.content())
        self.assertEqual(
            document["ProgramArguments"],
            [
                "/Users/test/Library/Application Support/ZAUR/runtime-home/.local/bin/hermes",
                "gateway",
                "run",
            ],
        )
        self.assertFalse(document["RunAtLoad"])
        self.assertFalse(document["KeepAlive"])
        env = document["EnvironmentVariables"]
        self.assertEqual(env["ZAUR_LLM_BASE_URL"], "http://127.0.0.1:11434/v1")
        self.assertEqual(env["ZAUR_MODEL_NAME"], "synthetic-model")
        self.assertIn("/runtime-home", env["HOME"])

    def test_create_is_idempotent_and_private(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            launch_agents = Path(directory) / "LaunchAgents"
            first = write_launch_agent(launch_agents, self.content())
            second = write_launch_agent(launch_agents, self.content())
            self.assertEqual(first, second)
            self.assertEqual(first.read_bytes(), self.content())
            self.assertEqual(first.stat().st_mode & 0o777, 0o600)

    def test_refuses_to_replace_different_file_or_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            launch_agents = Path(directory)
            target = launch_agents / "com.zaur.hermes.plist"
            target.write_bytes(b"operator config")
            with self.assertRaises(RuntimeError):
                write_launch_agent(launch_agents, self.content())
            target.unlink()
            target.symlink_to(Path(directory) / "other")
            with self.assertRaises(RuntimeError):
                write_launch_agent(launch_agents, self.content())


if __name__ == "__main__":
    unittest.main()
