from __future__ import annotations

import os
import stat
import unittest
from unittest import mock

from scripts.macos import isolated_gateway_supervisor as gateway


class GatewaySupervisorPolicyTests(unittest.TestCase):
    def test_runtime_preflight_checks_tmpfs_and_unprivileged_write(self) -> None:
        tmp = mock.Mock(st_uid=0, st_gid=0, st_mode=stat.S_IFDIR | 0o1777)
        run = mock.Mock(st_uid=0, st_gid=0, st_mode=stat.S_IFDIR | 0o755)
        with (
            mock.patch.object(gateway.Path, "stat", side_effect=(tmp, run)),
            mock.patch.object(gateway.os, "access", return_value=True),
            mock.patch.object(
                gateway.tempfile, "mkstemp", return_value=(99, "/tmp/check")
            ),
            mock.patch.object(gateway.os, "close"),
            mock.patch.object(gateway.os, "unlink"),
            mock.patch("builtins.print") as output,
        ):
            self.assertEqual(gateway.check_runtime(), 0)
        output.assert_called_once_with("isolated-runtime-check=ok", flush=True)

    def test_runtime_preflight_fails_closed_when_tmpfs_is_not_sticky(self) -> None:
        tmp = mock.Mock(st_uid=0, st_gid=0, st_mode=stat.S_IFDIR | 0o755)
        run = mock.Mock(st_uid=0, st_gid=0, st_mode=stat.S_IFDIR | 0o755)
        with (
            mock.patch.object(gateway.Path, "stat", side_effect=(tmp, run)),
            mock.patch.object(gateway.os, "access", return_value=True),
            self.assertRaisesRegex(gateway.SupervisorError, "permissions differ"),
        ):
            gateway.check_runtime()

    def test_child_command_must_be_the_pinned_gateway_launcher(self) -> None:
        good = (
            "/var/lib/zaur/hermes/tools/python-3.14.9-linux-arm64/bin/python3",
            "-I",
            "-c",
            gateway.HERMES_BOOTSTRAP,
            "gateway",
            "run",
        )
        self.assertTrue(gateway._is_child_argv(good))
        self.assertFalse(gateway._is_child_argv(("/usr/bin/python3", *good[1:])))
        self.assertFalse(gateway._is_child_argv((*good[:-1], "shell")))
        self.assertFalse(gateway._is_child_argv((*good[:3], "import os", *good[4:])))

    def test_supervisor_argv_must_name_fixed_script_and_run_action(self) -> None:
        self.assertTrue(
            gateway._is_supervisor_argv(
                ("/usr/bin/python3", gateway.SUPERVISOR_PATH, "run")
            )
        )
        self.assertFalse(
            gateway._is_supervisor_argv(("/usr/bin/python3", "/tmp/fake.py", "run"))
        )
        self.assertFalse(
            gateway._is_supervisor_argv(
                ("/usr/bin/python3", gateway.SUPERVISOR_PATH, "stop")
            )
        )

    def test_gateway_state_requires_both_exact_process_identities(self) -> None:
        state = {
            "supervisor_pid": 101,
            "supervisor_start": "start-a",
            "supervisor_argv": ["python3", gateway.SUPERVISOR_PATH, "run"],
            "child_pid": 102,
            "child_start": "start-b",
            "child_argv": [
                "/var/lib/zaur/hermes/tools/python-3.14.9-linux-arm64/bin/python3",
                "-I",
                "-c",
                gateway.HERMES_BOOTSTRAP,
                "gateway",
                "run",
            ],
        }
        with mock.patch.object(
            gateway,
            "_process_matches",
            side_effect=(True, True),
        ) as matches:
            self.assertTrue(gateway._valid_state(state))
        self.assertEqual(matches.call_count, 2)
        with mock.patch.object(
            gateway,
            "_process_matches",
            side_effect=(True, False),
        ):
            self.assertFalse(gateway._valid_state(state))

    def test_child_environment_is_allowlisted_and_policy_checked(self) -> None:
        fixed = {
            "HOME": "/home/zaur",
            "HERMES_HOME": gateway.HERMES_HOME,
            "XDG_STATE_HOME": gateway.HERMES_HOME + "/state",
            "ZAUR_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
            "ZAUR_DEFAULT_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
            "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11435/v1",
            "ZAUR_MODEL_NAME": "qwen3.5:4b",
            "ZAUR_MODEL_CONTEXT": "4096",
            "ZAUR_MODEL_MAX_OUTPUT_TOKENS": "768",
            "ZAUR_INFERENCE_PROFILE": "macos-isolated-docker",
            "OLLAMA_NO_CLOUD": "1",
            "PATH": "/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin",
        }
        process_env = {
            **fixed,
            gateway.TEST_TOOL_PROFILE_ENV: "",
            gateway.TEST_MEMORY_PROFILE_ENV: "",
            gateway.MEMORY_APPROVAL_SYNC_ENV: "",
        }
        with mock.patch.dict(os.environ, process_env, clear=True):
            self.assertEqual(gateway._trusted_child_environment(), fixed)
        with mock.patch.dict(
            os.environ,
            {**process_env, "HTTP_PROXY": "http://bad.invalid"},
            clear=True,
        ):
            self.assertNotIn("HTTP_PROXY", gateway._trusted_child_environment())
        with mock.patch.dict(
            os.environ,
            {**process_env, "ZAUR_LLM_BASE_URL": "http://example.invalid"},
            clear=True,
        ):
            with self.assertRaisesRegex(gateway.SupervisorError, "environment"):
                gateway._trusted_child_environment()

    def test_child_environment_propagates_only_one_exact_operator_test_profile(
        self,
    ) -> None:
        fixed = {
            "HOME": "/home/zaur",
            "HERMES_HOME": gateway.HERMES_HOME,
            "XDG_STATE_HOME": gateway.HERMES_HOME + "/state",
            "ZAUR_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
            "ZAUR_DEFAULT_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
            "ZAUR_LLM_BASE_URL": "http://127.0.0.1:11435/v1",
            "ZAUR_MODEL_NAME": "qwen3.5:4b",
            "ZAUR_MODEL_CONTEXT": "4096",
            "ZAUR_MODEL_MAX_OUTPUT_TOKENS": "768",
            "ZAUR_INFERENCE_PROFILE": "macos-isolated-docker",
            "OLLAMA_NO_CLOUD": "1",
            "PATH": "/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin",
        }
        for key, value in (
            (gateway.TEST_TOOL_PROFILE_ENV, "calculator"),
            (gateway.TEST_MEMORY_PROFILE_ENV, "sqlite-readonly"),
        ):
            with mock.patch.dict(
                os.environ,
                {
                    **fixed,
                    gateway.TEST_TOOL_PROFILE_ENV: "",
                    gateway.TEST_MEMORY_PROFILE_ENV: "",
                    gateway.MEMORY_APPROVAL_SYNC_ENV: "",
                    key: value,
                },
                clear=True,
            ):
                self.assertEqual(
                    gateway._trusted_child_environment(), {**fixed, key: value}
                )
        approved_memory = {
            **fixed,
            gateway.TEST_MEMORY_PROFILE_ENV: "sqlite-approved",
            gateway.MEMORY_APPROVAL_SYNC_ENV: "1",
        }
        with mock.patch.dict(
            os.environ,
            {**approved_memory, gateway.TEST_TOOL_PROFILE_ENV: ""},
            clear=True,
        ):
            self.assertEqual(gateway._trusted_child_environment(), approved_memory)

        for test_env in (
            {gateway.TEST_TOOL_PROFILE_ENV: "arbitrary"},
            {gateway.TEST_MEMORY_PROFILE_ENV: "writable"},
            {
                gateway.TEST_MEMORY_PROFILE_ENV: "sqlite-approved",
                gateway.MEMORY_APPROVAL_SYNC_ENV: "",
            },
            {
                gateway.TEST_MEMORY_PROFILE_ENV: "sqlite-readonly",
                gateway.MEMORY_APPROVAL_SYNC_ENV: "1",
            },
            {
                gateway.TEST_TOOL_PROFILE_ENV: "calculator",
                gateway.TEST_MEMORY_PROFILE_ENV: "sqlite-readonly",
            },
        ):
            with mock.patch.dict(os.environ, {**fixed, **test_env}, clear=True):
                with self.assertRaisesRegex(gateway.SupervisorError, "test"):
                    gateway._trusted_child_environment()

    def test_stop_refuses_stale_identity_without_signalling_any_pid(self) -> None:
        stale = {
            "supervisor_pid": 101,
            "supervisor_start": "wrong-start",
            "supervisor_argv": ["python3", gateway.SUPERVISOR_PATH, "run"],
            "child_pid": 102,
            "child_start": "wrong-child",
            "child_argv": [
                "/var/lib/zaur/hermes/tools/python-3.14.9-linux-arm64/bin/python3",
                "-I",
                "-c",
                gateway.HERMES_BOOTSTRAP,
                "gateway",
                "run",
            ],
        }
        with mock.patch.object(gateway, "_read_state", return_value=stale):
            with mock.patch.object(gateway, "_valid_state", return_value=False):
                with mock.patch.object(gateway.os, "kill") as kill:
                    with self.assertRaisesRegex(gateway.SupervisorError, "stale"):
                        gateway.stop_gateway()
        kill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
