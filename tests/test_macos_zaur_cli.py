from __future__ import annotations

from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.macos import zaur_runtime_checks as checks


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MACOS_CLI = PROJECT_ROOT / "scripts" / "macos" / "zaur"
CHECKER = PROJECT_ROOT / "scripts" / "macos" / "zaur_runtime_checks.py"


class Completed:
    def __init__(self, stdout: str, returncode: int = 0):
        self.stdout = stdout
        self.returncode = returncode


class FakeResponse:
    def __init__(self, payload: dict[str, object], status: int = 200):
        self.status = status
        self.payload = json.dumps(payload).encode()

    def read(self, size: int = -1) -> bytes:
        return self.payload[:size]


class FakeConnection:
    def __init__(self, host: str, port: int, timeout: int):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.paths: list[str] = []

    def request(self, method: str, path: str, headers: dict[str, str]) -> None:
        assert method == "GET"
        self.paths.append(path)

    def getresponse(self) -> FakeResponse:
        if self.paths[-1] == "/api/version":
            return FakeResponse({"version": "0.40.test"})
        if self.paths[-1] == "/api/tags":
            return FakeResponse({"models": [{"name": checks.REQUIRED_MODEL}]})
        raise AssertionError(f"unexpected request path: {self.paths[-1]}")

    def close(self) -> None:
        pass


def lsof_row(address: str, pid: int = 42) -> str:
    return f"ollama {pid} zaur 7u IPv4 0x1234 0t0 TCP {address} (LISTEN)"


class OllamaCheckTests(unittest.TestCase):
    def test_check_is_get_only_and_does_not_claim_cloud_state(self) -> None:
        process_calls: list[list[str]] = []
        connection: FakeConnection | None = None

        def fake_run(argv, **kwargs):
            process_calls.append(list(argv))
            self.assertEqual(argv[0], "/fake/lsof")
            return Completed(
                "COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME\n"
                + lsof_row("127.0.0.1:11434")
            )

        def fake_connection(host, port, timeout):
            nonlocal connection
            connection = FakeConnection(host, port, timeout)
            return connection

        result = checks.check_ollama(
            lsof_path="/fake/lsof", run=fake_run, connection_factory=fake_connection
        )

        self.assertEqual(result["model"], "qwen3.5:4b")
        self.assertEqual(result["version"], "0.40.test")
        self.assertEqual(result["listeners"], "127.0.0.1:11434")
        self.assertIn("not reported by Ollama API", result["cloud"])
        self.assertEqual(process_calls[0][1:], ["-nP", "-iTCP:11434", "-sTCP:LISTEN"])
        self.assertEqual(len(process_calls), 1)
        self.assertIsNotNone(connection)
        self.assertEqual(connection.host, "127.0.0.1")
        self.assertEqual(connection.port, 11434)
        self.assertEqual(connection.paths, ["/api/version", "/api/tags"])

    def test_wildcard_listener_fails_before_network_request(self) -> None:
        made_connection = False

        def fake_run(argv, **kwargs):
            return Completed(lsof_row("*:11434"))

        def fake_connection(*args, **kwargs):
            nonlocal made_connection
            made_connection = True
            return FakeConnection(*args, **kwargs)

        with self.assertRaisesRegex(checks.RuntimeCheckError, "loopback only"):
            checks.check_ollama(
                lsof_path="/fake/lsof", run=fake_run, connection_factory=fake_connection
            )
        self.assertFalse(made_connection)

    def test_check_never_reads_server_process_environment(self) -> None:
        commands: list[list[str]] = []

        def fake_run(argv, **kwargs):
            commands.append(list(argv))
            return Completed(lsof_row("127.0.0.1:11434"))

        checks.check_ollama(
            lsof_path="/fake/lsof",
            run=fake_run,
            connection_factory=FakeConnection,
        )
        self.assertEqual(commands, [["/fake/lsof", "-nP", "-iTCP:11434", "-sTCP:LISTEN"]])

    def test_missing_model_fails_without_any_pull_command(self) -> None:
        class NoModelConnection(FakeConnection):
            def getresponse(self) -> FakeResponse:
                if self.paths[-1] == "/api/version":
                    return FakeResponse({"version": "0.40.test"})
                return FakeResponse({"models": [{"name": "unrelated"}]})

        calls: list[list[str]] = []

        def fake_run(argv, **kwargs):
            calls.append(list(argv))
            return Completed(lsof_row("127.0.0.1:11434"))

        with self.assertRaisesRegex(checks.RuntimeCheckError, "required local model is not installed"):
            checks.check_ollama(
                lsof_path="/fake/lsof", run=fake_run, connection_factory=NoModelConnection
            )
        self.assertEqual(calls, [["/fake/lsof", "-nP", "-iTCP:11434", "-sTCP:LISTEN"]])

    def test_runtime_health_uses_effective_session_probe_without_submitting_prompt(self) -> None:
        calls: list[str] = []

        class FakeSession:
            runtime_session_id = "ephemeral-runtime-session"
            _expected_model = checks.REQUIRED_MODEL

        class FakeClient:
            EXPECTED_PROVIDER = "custom"

            class ZaurChatError(Exception):
                pass

            @staticmethod
            @asynccontextmanager
            async def open_live_session(*, env, timeout_seconds):
                calls.append("open_live_session")
                assert env["ZAUR_LIVE_OLLAMA"] == "1"
                assert timeout_seconds == 30
                # The fake deliberately has no submit method: health must not infer.
                yield FakeSession()

        env = {
            "ZAUR_LIVE_OLLAMA": "1",
            "ZAUR_MODEL_NAME": checks.REQUIRED_MODEL,
            "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
        }
        with patch.object(checks.importlib, "import_module", return_value=FakeClient):
            result = checks.check_runtime(Path("/tmp/zaur_live_chat.py"), env=env)
        self.assertEqual(calls, ["open_live_session"])
        self.assertEqual(result["tools"], "0")
        self.assertEqual(result["mcp"], "0")
        self.assertEqual(result["provider"], "custom")


class MacosCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.base = self.root / "zaur"
        self.runtime_home = self.base / "runtime-home"
        self.launcher = self.runtime_home / ".local" / "bin" / "hermes"
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_text("#!/bin/sh\nexit 99\n")
        self.launcher.chmod(0o755)
        self.python = self.root / "python"
        self.python.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$ZAUR_TEST_CALLS\"\nexit \"${ZAUR_TEST_CHILD_EXIT:-0}\"\n"
        )
        self.python.chmod(0o755)
        self.client = self.root / "zaur_live_chat.py"
        self.client.write_text("# synthetic client path for CLI dispatch test\n")
        self.client.chmod(0o600)
        self.calls = self.root / "calls.txt"

    def run_cli(self, command: str, *args: str, extra: dict[str, str] | None = None):
        env = os.environ.copy()
        env.update(
            {
                "HOME": str(self.home),
                "ZAUR_HOME": str(self.base),
                "ZAUR_MODEL_NAME": checks.REQUIRED_MODEL,
                "ZAUR_PYTHON": str(self.python),
                "ZAUR_LIVE_CHAT_CLIENT": str(self.client),
                "ZAUR_TEST_CALLS": str(self.calls),
                "PATH": "/usr/bin:/bin",
            }
        )
        if extra:
            env.update(extra)
        return subprocess.run(
            ["/bin/bash", str(MACOS_CLI), command, *args],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_start_and_restart_fail_closed_without_launchctl(self) -> None:
        for verb in ("start", "restart"):
            with self.subTest(verb=verb):
                result = self.run_cli(verb)
                self.assertEqual(result.returncode, 65)
                self.assertIn("unconfined Hermes LaunchAgent", result.stderr)
                self.assertFalse(self.calls.exists())

    def test_logs_tails_the_native_gateway_log_without_blocking_test(self) -> None:
        fake_tail = self.root / "tail"
        fake_tail.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$ZAUR_TEST_CALLS\"\nexit 0\n"
        )
        fake_tail.chmod(0o755)
        result = self.run_cli("logs", extra={"PATH": f"{self.root}:/usr/bin:/bin"})

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.calls.read_text().strip(),
            f"-f {self.base / 'hermes' / 'logs' / 'gateway.log'}",
        )

    def test_chat_uses_live_client_and_passes_args_without_hermes_chat(self) -> None:
        result = self.run_cli("chat", "--prompt", "synthetic")
        self.assertEqual(result.returncode, 0, result.stderr)
        called = self.calls.read_text()
        self.assertIn(str(self.client), called)
        self.assertIn("--prompt synthetic", called)
        self.assertNotIn(" hermes chat", called)

    def test_chat_rejects_another_model_before_running_client(self) -> None:
        result = self.run_cli("chat", "--prompt", "synthetic", extra={"ZAUR_MODEL_NAME": "other:1b"})
        self.assertEqual(result.returncode, 14)
        self.assertIn("Phase 1C", result.stderr)
        self.assertFalse(self.calls.exists())

    def test_ollama_check_dispatches_read_only_checker(self) -> None:
        fake_python = self.root / "python3"
        fake_python.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$ZAUR_TEST_CALLS\"\nexit 0\n"
        )
        fake_python.chmod(0o755)
        result = self.run_cli("ollama-check", extra={"PATH": f"{self.root}:/usr/bin:/bin"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{CHECKER} ollama", self.calls.read_text())

    def test_health_checks_ollama_then_existing_gateway_without_starting_it(self) -> None:
        fake_python3 = self.root / "python3"
        fake_python3.write_text(
            "#!/bin/sh\nprintf 'ollama-check %s\\n' \"$*\" >> \"$ZAUR_TEST_CALLS\"\nexit 0\n"
        )
        fake_python3.chmod(0o755)
        result = self.run_cli("health", extra={"PATH": f"{self.root}:/usr/bin:/bin"})
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls.read_text().splitlines()
        self.assertEqual(len(calls), 2)
        self.assertIn(f"{CHECKER} ollama", calls[0])
        self.assertIn(f"{CHECKER} runtime --client {self.client}", calls[1])
        self.assertTrue(self.launcher.exists())
        self.assertNotIn("gateway run", "\n".join(calls))


if __name__ == "__main__":
    unittest.main()
