from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from scripts.macos import zaur_isolated_runtime as runtime


class RuntimeExecuteApiTests(unittest.TestCase):
    def test_execute_dispatches_only_named_actions(self) -> None:
        fake = mock.Mock()
        with mock.patch.object(runtime, "RuntimeSupervisor", return_value=fake):
            self.assertEqual(
                runtime.execute(
                    "chat",
                    project_root=Path(__file__).resolve().parents[1],
                    docker_context="desktop-linux",
                    prompt="Synthetic hello",
                ),
                fake.chat.return_value,
            )
        fake.chat.assert_called_once_with(
            "Synthetic hello",
            interactive=False,
            resume_session=None,
            show_session_key=False,
            metrics_json=False,
        )

    def test_execute_rejects_an_unrecognized_operation(self) -> None:
        with mock.patch.object(runtime, "RuntimeSupervisor"):
            with self.assertRaisesRegex(runtime.RuntimeControlError, "unsupported"):
                runtime.execute(
                    "docker",
                    project_root=Path(__file__).resolve().parents[1],
                    docker_context="desktop-linux",
                )

    def test_execute_rejects_a_different_project_root(self) -> None:
        with mock.patch.object(runtime, "RuntimeSupervisor") as supervisor:
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "this ZAUR checkout"
            ):
                runtime.execute(
                    "status",
                    project_root=Path("/tmp/another-project"),
                    docker_context="desktop-linux",
                )
        supervisor.assert_not_called()

    def test_entrypoint_requires_fixed_context_and_has_no_raw_docker_argv(self) -> None:
        with mock.patch.object(runtime, "execute", return_value="stopped") as execute:
            with mock.patch("builtins.print"):
                self.assertEqual(
                    runtime.main(["status", "--docker-context", "desktop-linux"]), 0
                )
        self.assertEqual(execute.call_args.kwargs["docker_context"], "desktop-linux")
        execute.assert_called_once()
        with self.assertRaises(SystemExit):
            runtime.main(
                ["status", "--docker-context", "desktop-linux", "--", "--privileged"]
            )
        with self.assertRaises(SystemExit):
            runtime.main(
                [
                    "broker-run",
                    "--docker-context",
                    "desktop-linux",
                    "--container-id",
                    "a" * 64,
                ]
            )


if __name__ == "__main__":
    unittest.main()
