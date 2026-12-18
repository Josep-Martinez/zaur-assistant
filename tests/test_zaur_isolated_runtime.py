from __future__ import annotations

import json
import os
from pathlib import Path
import shlex
import stat
import tempfile
import unittest
from contextlib import nullcontext
from unittest import mock

from scripts.macos import zaur_isolated_runtime as runtime


CONTAINER_ID = "a" * 64
IMAGE_ID = "sha256:" + "b" * 64
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def compose_config() -> dict[str, object]:
    return {
        "services": {
            "hermes": {
                "image": runtime.ISOLATED_IMAGE,
                "build": {
                    "context": str(PROJECT_ROOT),
                    "dockerfile": "Dockerfile",
                    "args": {
                        "UBUNTU_IMAGE": runtime._pinned_ubuntu_image(PROJECT_ROOT)
                    },
                },
                "command": ["/bin/sleep", "infinity"],
                "init": True,
                "restart": "no",
                "cap_add": [],
                "devices": [],
                "volumes_from": [],
                "tmpfs": [
                    "/tmp:rw,noexec,nosuid,nodev,size=64m",
                    "/run:rw,noexec,nosuid,nodev,size=8m",
                ],
                "network_mode": "none",
                "read_only": True,
                "privileged": False,
                "ports": None,
                "cap_drop": ["ALL"],
                "security_opt": ["no-new-privileges:true"],
                "user": "10001:10001",
                "pids_limit": 128,
                "mem_limit": "4g",
                "cpus": 2.0,
                "volumes": [
                    {
                        "type": "volume",
                        "source": "hermes_data",
                        "target": "/var/lib/zaur/hermes",
                    },
                ],
                "environment": {
                    "HOME": "/home/zaur",
                    "HERMES_HOME": runtime.HERMES_HOME,
                    "HERMES_RUNTIME_PROFILE": "zaur-locked",
                    "HERMES_RUNTIME_ROOT": "/opt/zaur/hermes-runtime",
                    "XDG_STATE_HOME": "/var/lib/zaur/hermes/state",
                    "ZAUR_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
                    "ZAUR_DEFAULT_CONFIG_FILE": "/opt/zaur/config/hermes.yaml",
                    "ZAUR_LLM_BASE_URL": runtime.INFERENCE_URL,
                    "ZAUR_MODEL_NAME": runtime.MODEL_NAME,
                    "ZAUR_MODEL_CONTEXT": str(runtime.MODEL_CONTEXT_TOKENS),
                    "ZAUR_MODEL_MAX_OUTPUT_TOKENS": str(
                        runtime.MODEL_MAX_OUTPUT_TOKENS
                    ),
                    "ZAUR_HERMES_BIN": runtime.HERMES_COMMAND,
                    "ZAUR_LIVE_OLLAMA": "1",
                    "ZAUR_INFERENCE_PROFILE": runtime.INFERENCE_PROFILE,
                    "OLLAMA_NO_CLOUD": "1",
                    runtime.TEST_TOOL_PROFILE_ENV: "",
                    runtime.TEST_MEMORY_PROFILE_ENV: "",
                    runtime.MEMORY_APPROVAL_SYNC_ENV: "",
                },
            }
        },
        "volumes": {"hermes_data": {"name": f"{runtime.PROJECT_NAME}_hermes_data"}},
    }


def inspect_container() -> dict[str, object]:
    return {
        "Id": CONTAINER_ID,
        "Image": IMAGE_ID,
        "Config": {
            "Image": runtime.ISOLATED_IMAGE,
            "User": "10001:10001",
            "Entrypoint": [runtime.CONTAINER_ENTRYPOINT],
            "Cmd": ["/bin/sleep", "infinity"],
            "Labels": {
                "com.docker.compose.project": runtime.PROJECT_NAME,
                "com.docker.compose.service": runtime.SERVICE_NAME,
            },
            "Env": [
                "PATH=/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin",
                "PYTHONDONTWRITEBYTECODE=1",
                "PYTHONUNBUFFERED=1",
                "HOME=/home/zaur",
                "HERMES_HOME=/var/lib/zaur/hermes",
                "HERMES_RUNTIME_PROFILE=zaur-locked",
                "HERMES_RUNTIME_ROOT=/opt/zaur/hermes-runtime",
                "XDG_STATE_HOME=/var/lib/zaur/hermes/state",
                "ZAUR_CONFIG_FILE=/opt/zaur/config/hermes.yaml",
                "ZAUR_DEFAULT_CONFIG_FILE=/opt/zaur/config/hermes.yaml",
                f"ZAUR_LLM_BASE_URL={runtime.INFERENCE_URL}",
                f"ZAUR_MODEL_NAME={runtime.MODEL_NAME}",
                f"ZAUR_MODEL_CONTEXT={runtime.MODEL_CONTEXT_TOKENS}",
                f"ZAUR_MODEL_MAX_OUTPUT_TOKENS={runtime.MODEL_MAX_OUTPUT_TOKENS}",
                f"ZAUR_HERMES_BIN={runtime.HERMES_COMMAND}",
                "ZAUR_LIVE_OLLAMA=1",
                f"ZAUR_INFERENCE_PROFILE={runtime.INFERENCE_PROFILE}",
                "OLLAMA_NO_CLOUD=1",
                f"{runtime.TEST_TOOL_PROFILE_ENV}=",
                f"{runtime.TEST_MEMORY_PROFILE_ENV}=",
                f"{runtime.MEMORY_APPROVAL_SYNC_ENV}=",
            ],
        },
        "State": {"Running": True},
        "Path": runtime.CONTAINER_ENTRYPOINT,
        "Args": ["/bin/sleep", "infinity"],
        "HostConfig": {
            "ReadonlyRootfs": True,
            "Privileged": False,
            "NetworkMode": "none",
            "CapDrop": ["ALL"],
            "CapAdd": [],
            "SecurityOpt": ["no-new-privileges:true"],
            "PortBindings": {},
            "PidsLimit": 128,
            "Memory": 4 * 1024**3,
            "NanoCpus": 2_000_000_000,
            "Devices": [],
            "Binds": [f"{runtime.PROJECT_NAME}_hermes_data:/var/lib/zaur/hermes:rw"],
            "VolumesFrom": [],
            "PidMode": "",
            "IpcMode": "private",
            "Tmpfs": {
                "/tmp": "rw,noexec,nosuid,nodev,size=67108864",
                "/run": "rw,noexec,nosuid,nodev,size=8388608",
            },
        },
        "Mounts": [
            {"Type": "tmpfs", "Destination": "/tmp"},
            {"Type": "tmpfs", "Destination": "/run"},
            {
                "Type": "volume",
                "Name": f"{runtime.PROJECT_NAME}_hermes_data",
                "Source": f"/var/lib/docker/volumes/{runtime.PROJECT_NAME}_hermes_data/_data",
                "Destination": "/var/lib/zaur/hermes",
                "Driver": "local",
                "RW": True,
            },
        ],
    }


class RuntimePolicyTests(unittest.TestCase):
    def test_compose_policy_accepts_fixed_isolated_service(self) -> None:
        runtime.validate_compose_config(compose_config(), project_root=PROJECT_ROOT)

    def test_compose_policy_rejects_host_network_and_missing_limits(self) -> None:
        config = compose_config()
        config["services"]["hermes"]["network_mode"] = "host"  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "network_mode none"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        del config["services"]["hermes"]["pids_limit"]  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "finite pids_limit"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        config["services"]["hermes"]["cap_add"] = ["SYS_ADMIN"]  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "extra capabilities"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        config["services"]["hermes"]["command"] = ["/bin/sh", "-c", "anything"]  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "fixed idle command"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

    def test_compose_policy_enforces_resource_ceilings(self) -> None:
        # The checked-in 2 CPU / 4 GiB / 128 PID configuration is accepted.
        runtime.validate_compose_config(compose_config(), project_root=PROJECT_ROOT)
        mutations = (
            ("pids_limit", 129, "pids_limit exceeds policy maximum"),
            ("mem_limit", "5g", "mem_limit exceeds policy maximum"),
            ("cpus", 2.01, "cpus exceeds policy maximum"),
        )
        for key, value, message in mutations:
            config = compose_config()
            config["services"]["hermes"][key] = value  # type: ignore[index]
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(runtime.RuntimeControlError, message),
            ):
                runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

    def test_compose_policy_rejects_undeclared_environment_and_env_file(self) -> None:
        config = compose_config()
        config["services"]["hermes"]["environment"]["UNDECLARED_SETTING"] = "1"  # type: ignore[index]
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "undeclared variables"
        ):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        config["services"]["hermes"]["env_file"] = ["runtime.env"]  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "env_file"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

    def test_operator_test_profiles_are_exact_mutually_exclusive_and_off_by_default(
        self,
    ) -> None:
        normal = compose_config()
        runtime.validate_compose_config(normal, project_root=PROJECT_ROOT)
        environment = normal["services"]["hermes"]["environment"]  # type: ignore[index]
        self.assertEqual(environment[runtime.TEST_TOOL_PROFILE_ENV], "")
        self.assertEqual(environment[runtime.TEST_MEMORY_PROFILE_ENV], "")

        calculator = compose_config()
        calculator_env = calculator["services"]["hermes"]["environment"]  # type: ignore[index]
        calculator_env[runtime.TEST_TOOL_PROFILE_ENV] = runtime.TEST_TOOL_PROFILE
        runtime.validate_compose_config(
            calculator,
            project_root=PROJECT_ROOT,
            test_tool_profile=runtime.TEST_TOOL_PROFILE,
        )
        with self.assertRaisesRegex(runtime.RuntimeControlError, "fixed policy"):
            runtime.validate_compose_config(calculator, project_root=PROJECT_ROOT)

        memory = compose_config()
        memory_env = memory["services"]["hermes"]["environment"]  # type: ignore[index]
        memory_env[runtime.TEST_MEMORY_PROFILE_ENV] = runtime.TEST_MEMORY_PROFILE
        runtime.validate_compose_config(
            memory,
            project_root=PROJECT_ROOT,
            test_memory_profile=runtime.TEST_MEMORY_PROFILE,
        )
        with self.assertRaisesRegex(runtime.RuntimeControlError, "fixed policy"):
            runtime.validate_compose_config(memory, project_root=PROJECT_ROOT)

        with self.assertRaisesRegex(runtime.RuntimeControlError, "mutually exclusive"):
            runtime._expected_compose_environment(
                runtime.TEST_TOOL_PROFILE, runtime.TEST_MEMORY_PROFILE
            )
        calculator_env[runtime.TEST_MEMORY_PROFILE_ENV] = runtime.TEST_MEMORY_PROFILE
        with self.assertRaisesRegex(runtime.RuntimeControlError, "mutually exclusive"):
            runtime.validate_compose_config(
                calculator,
                project_root=PROJECT_ROOT,
                test_tool_profile=runtime.TEST_TOOL_PROFILE,
                test_memory_profile=runtime.TEST_MEMORY_PROFILE,
            )

    def test_supervisor_does_not_inherit_test_profiles_from_host_environment(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(
                os.environ,
                {
                    runtime.TEST_TOOL_PROFILE_ENV: runtime.TEST_TOOL_PROFILE,
                    runtime.TEST_MEMORY_PROFILE_ENV: runtime.TEST_MEMORY_PROFILE,
                },
                clear=False,
            ):
                ordinary = runtime.RuntimeSupervisor(
                    project_root=PROJECT_ROOT,
                    docker_context="desktop-linux",
                    state_dir=Path(tmp) / "ordinary-state",
                    docker_binary="/bin/echo",
                )
                self.assertEqual(ordinary.env[runtime.TEST_TOOL_PROFILE_ENV], "")
                self.assertEqual(ordinary.env[runtime.TEST_MEMORY_PROFILE_ENV], "")

            calculator = runtime.RuntimeSupervisor(
                project_root=PROJECT_ROOT,
                docker_context="desktop-linux",
                state_dir=Path(tmp) / "calculator-state",
                docker_binary="/bin/echo",
                test_tool_profile=runtime.TEST_TOOL_PROFILE,
            )
            self.assertEqual(
                calculator.env[runtime.TEST_TOOL_PROFILE_ENV],
                runtime.TEST_TOOL_PROFILE,
            )
            self.assertEqual(calculator.env[runtime.TEST_MEMORY_PROFILE_ENV], "")
            calculator_config = compose_config()
            calculator_config["services"]["hermes"]["environment"][  # type: ignore[index]
                runtime.TEST_TOOL_PROFILE_ENV
            ] = calculator.env[runtime.TEST_TOOL_PROFILE_ENV]
            runtime.validate_compose_config(
                calculator_config,
                project_root=PROJECT_ROOT,
                test_tool_profile=runtime.TEST_TOOL_PROFILE,
            )

            memory = runtime.RuntimeSupervisor(
                project_root=PROJECT_ROOT,
                docker_context="desktop-linux",
                state_dir=Path(tmp) / "memory-state",
                docker_binary="/bin/echo",
                test_memory_profile=runtime.TEST_MEMORY_PROFILE,
            )
            self.assertEqual(memory.env[runtime.TEST_TOOL_PROFILE_ENV], "")
            self.assertEqual(
                memory.env[runtime.TEST_MEMORY_PROFILE_ENV],
                runtime.TEST_MEMORY_PROFILE,
            )
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "mutually exclusive"
            ):
                runtime.RuntimeSupervisor(
                    project_root=PROJECT_ROOT,
                    docker_context="desktop-linux",
                    state_dir=Path(tmp) / "conflict-state",
                    docker_binary="/bin/echo",
                    test_tool_profile=runtime.TEST_TOOL_PROFILE,
                    test_memory_profile=runtime.TEST_MEMORY_PROFILE,
                )

    def test_test_profiles_are_only_cli_lifecycle_options(self) -> None:
        with self.assertRaises(SystemExit) as error:
            runtime.main(
                [
                    "chat",
                    "--docker-context",
                    "desktop-linux",
                    "--test-tool-profile",
                    "calculator",
                    "--prompt",
                    "synthetic",
                ]
            )
        self.assertEqual(error.exception.code, 2)

        with mock.patch.object(runtime, "execute", return_value=0) as execute:
            self.assertEqual(
                runtime.main(
                    [
                        "start",
                        "--docker-context",
                        "desktop-linux",
                        "--test-memory-profile",
                        "sqlite-approved",
                    ]
                ),
                0,
            )
        self.assertEqual(
            execute.call_args.kwargs["test_memory_profile"],
            runtime.TEST_MEMORY_APPROVED_PROFILE,
        )
        approved_env = runtime._environment(
            Path("/tmp/zaur-test"),
            "desktop-linux",
            test_memory_profile=runtime.TEST_MEMORY_APPROVED_PROFILE,
        )
        self.assertEqual(approved_env[runtime.MEMORY_APPROVAL_SYNC_ENV], "1")
        readonly_env = runtime._environment(
            Path("/tmp/zaur-test"),
            "desktop-linux",
            test_memory_profile=runtime.TEST_MEMORY_PROFILE,
        )
        self.assertEqual(readonly_env[runtime.MEMORY_APPROVAL_SYNC_ENV], "")

        with self.assertRaises(SystemExit) as error:
            runtime.main(
                [
                    "start",
                    "--docker-context",
                    "desktop-linux",
                    "--test-tool-profile",
                    "calculator",
                    "--test-memory-profile",
                    "sqlite-readonly",
                ]
            )
        self.assertEqual(error.exception.code, 2)

    def test_compose_policy_rejects_host_mounts_and_unexpected_service(self) -> None:
        config = compose_config()
        config["services"]["hermes"]["volumes"][0]["type"] = "bind"  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "host bind mount"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        config["services"]["gateway"] = {}
        with self.assertRaisesRegex(runtime.RuntimeControlError, "only the Hermes"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        config["services"]["hermes"]["tmpfs"][0] = "/tmp:rw,size=64m"  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "disable exec"):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

    def test_compose_policy_rejects_host_backed_named_volume_options(self) -> None:
        config = compose_config()
        config["volumes"]["hermes_data"]["driver"] = "local"  # type: ignore[index]
        config["volumes"]["hermes_data"]["driver_opts"] = {  # type: ignore[index]
            "type": "none",
            "o": "bind",
            "device": "/host_mnt/Users/example",
        }
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "fixed Docker-managed volume"
        ):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

    def test_compose_build_rejects_context_escape_and_unreviewed_inputs(self) -> None:
        mutations = (
            (
                lambda build: build.update(context=str(PROJECT_ROOT.parent)),
                "context escapes",
            ),
            (
                lambda build: build.update(dockerfile="../Dockerfile"),
                "fixed project Dockerfile",
            ),
            (
                lambda build: build.update(args={**build["args"], "EXTRA": "value"}),
                "build arguments",
            ),
            (
                lambda build: build.update(secrets=["host-secret"]),
                "extra or missing inputs",
            ),
            (lambda build: build.update(ssh=["default"]), "extra or missing inputs"),
            (lambda build: build.update(network="host"), "extra or missing inputs"),
        )
        for mutate, message in mutations:
            config = compose_config()
            mutate(config["services"]["hermes"]["build"])  # type: ignore[index]
            with (
                self.subTest(message=message),
                self.assertRaisesRegex(runtime.RuntimeControlError, message),
            ):
                runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

        config = compose_config()
        config["secrets"] = {"host-secret": {"file": "/tmp/private"}}
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "cannot declare secrets"
        ):
            runtime.validate_compose_config(config, project_root=PROJECT_ROOT)

    def test_effective_inspect_rejects_changed_identity_and_mounts(self) -> None:
        self.assertEqual(
            runtime.validate_container_inspect(inspect_container()), CONTAINER_ID
        )
        value = inspect_container()
        value["Config"]["Labels"]["com.docker.compose.project"] = "other"  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "not owned"):
            runtime.validate_container_inspect(value)

        value = inspect_container()
        value["Mounts"] = []
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "single isolated ZAUR data volume"
        ):
            runtime.validate_container_inspect(value)

        value = inspect_container()
        value["Args"] = ["sh", "-c", "unexpected"]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "fixed idle process"):
            runtime.validate_container_inspect(value)

        value = inspect_container()
        value["HostConfig"]["Binds"] = ["/Users/example:/host:ro"]  # type: ignore[index]
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "bind declaration differs"
        ):
            runtime.validate_container_inspect(value)

        for field, malicious_value in (
            ("Driver", "local-bind"),
            ("RW", False),
            ("Source", "/host_mnt/Users/example"),
            ("Type", "bind"),
            ("Name", "other-volume"),
        ):
            value = inspect_container()
            value["Mounts"][2][field] = malicious_value  # type: ignore[index]
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(
                    runtime.RuntimeControlError, "unapproved, host-backed"
                ),
            ):
                runtime.validate_container_inspect(value)

        value = inspect_container()
        value["HostConfig"]["Tmpfs"]["/tmp"] = "rw,size=67108864"  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "tmpfs options"):
            runtime.validate_container_inspect(value)

    def test_effective_inspect_enforces_resource_ceilings(self) -> None:
        # Effective inspect at 2 CPU / 4 GiB / 128 PID is accepted.
        runtime.validate_container_inspect(inspect_container())
        mutations = (
            ("PidsLimit", 129),
            ("Memory", 4 * 1024**3 + 1),
            ("NanoCpus", 2_000_000_001),
        )
        for key, value in mutations:
            container = inspect_container()
            container["HostConfig"][key] = value  # type: ignore[index]
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(
                    runtime.RuntimeControlError, "exceed policy maximum"
                ),
            ):
                runtime.validate_container_inspect(container)

    def test_effective_inspect_rejects_undeclared_or_duplicate_environment(
        self,
    ) -> None:
        value = inspect_container()
        value["Config"]["Env"].append("UNDECLARED_SETTING=1")  # type: ignore[index]
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "undeclared environment variables"
        ):
            runtime.validate_container_inspect(value)

        value = inspect_container()
        value["Config"]["Env"].append("OLLAMA_NO_CLOUD=0")  # type: ignore[index]
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "duplicate or empty key"
        ):
            runtime.validate_container_inspect(value)

    def test_effective_inspect_binds_container_test_profile(self) -> None:
        value = inspect_container()
        value["Config"]["Env"] = [  # type: ignore[index]
            f"{runtime.TEST_TOOL_PROFILE_ENV}={runtime.TEST_TOOL_PROFILE}"
            if item.startswith(f"{runtime.TEST_TOOL_PROFILE_ENV}=")
            else item
            for item in value["Config"]["Env"]  # type: ignore[index]
        ]
        runtime.validate_container_inspect(
            value, test_tool_profile=runtime.TEST_TOOL_PROFILE
        )
        with self.assertRaisesRegex(runtime.RuntimeControlError, "fixed policy"):
            runtime.validate_container_inspect(value)

        value = inspect_container()
        value["Config"]["Env"] = [  # type: ignore[index]
            f"{runtime.TEST_MEMORY_PROFILE_ENV}={runtime.TEST_MEMORY_PROFILE}"
            if item.startswith(f"{runtime.TEST_MEMORY_PROFILE_ENV}=")
            else item
            for item in value["Config"]["Env"]  # type: ignore[index]
        ]
        runtime.validate_container_inspect(
            value, test_memory_profile=runtime.TEST_MEMORY_PROFILE
        )

        value["Config"]["Env"] = [  # type: ignore[index]
            f"{runtime.TEST_TOOL_PROFILE_ENV}={runtime.TEST_TOOL_PROFILE}"
            if item.startswith(f"{runtime.TEST_TOOL_PROFILE_ENV}=")
            else item
            for item in value["Config"]["Env"]  # type: ignore[index]
        ]
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "conflicting test profiles"
        ):
            runtime._container_test_profiles(value)

    def test_effective_inspect_rejects_wrong_model_or_running_state(self) -> None:
        value = inspect_container()
        model_env_index = next(
            index
            for index, entry in enumerate(value["Config"]["Env"])
            if entry.startswith("ZAUR_MODEL_NAME=")
        )
        value["Config"]["Env"][model_env_index] = "ZAUR_MODEL_NAME=other:latest"  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "model configuration"):
            runtime.validate_container_inspect(value)
        value = inspect_container()
        value["State"]["Running"] = False  # type: ignore[index]
        with self.assertRaisesRegex(runtime.RuntimeControlError, "not running"):
            runtime.validate_container_inspect(value)

    def test_stopped_verified_legacy_context_is_allowed_only_for_retirement(
        self,
    ) -> None:
        legacy = inspect_container()
        legacy["Config"]["Env"] = [  # type: ignore[index]
            "ZAUR_MODEL_CONTEXT=65536"
            if item.startswith("ZAUR_MODEL_CONTEXT=")
            else item
            for item in legacy["Config"]["Env"]  # type: ignore[index]
        ]
        with self.assertRaises(runtime.RuntimeControlError):
            runtime.validate_container_inspect(
                legacy, expected_id=CONTAINER_ID, require_running=False
            )
        runtime.validate_container_inspect(
            legacy,
            expected_id=CONTAINER_ID,
            require_running=False,
            allow_legacy_config_for_stop=True,
        )
        with self.assertRaises(runtime.RuntimeControlError):
            runtime.validate_container_inspect(
                legacy,
                expected_id=CONTAINER_ID,
                require_running=True,
                allow_legacy_config_for_stop=True,
            )

    def test_remote_and_non_socket_docker_contexts_are_rejected(self) -> None:
        with self.assertRaisesRegex(runtime.RuntimeControlError, "local Unix-socket"):
            runtime._context_endpoint(json.dumps({"Host": "tcp://192.0.2.9:2376"}))
        with self.assertRaisesRegex(runtime.RuntimeControlError, "local Unix-socket"):
            runtime._context_endpoint(json.dumps({"Host": "ssh://builder"}))
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "approved local paths"
        ):
            runtime._context_endpoint(json.dumps({"Host": "unix:///tmp/docker.sock"}))

    def test_approved_context_socket_must_really_be_a_socket(self) -> None:
        endpoint = "unix:///var/run/docker.sock"
        with mock.patch.object(
            Path, "stat", return_value=mock.Mock(st_mode=stat.S_IFSOCK)
        ):
            self.assertEqual(
                runtime._context_endpoint(json.dumps({"Host": endpoint})), endpoint
            )
        with mock.patch.object(
            Path, "stat", return_value=mock.Mock(st_mode=stat.S_IFREG)
        ):
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "not a Unix socket"
            ):
                runtime._context_endpoint(json.dumps({"Host": endpoint}))


class RuntimeManagerTests(unittest.TestCase):
    def manager(self, tmp: str) -> runtime.RuntimeSupervisor:
        return runtime.RuntimeSupervisor(
            project_root=Path(tmp),
            docker_context="desktop-linux",
            state_dir=Path(tmp) / "state",
            docker_binary="/bin/echo",
        )

    def test_gateway_attach_probe_discards_ticket_and_uses_fixed_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._run = mock.Mock(  # type: ignore[method-assign]
                return_value=mock.Mock(
                    returncode=0,
                    stdout=json.dumps(
                        {
                            "state": "ready",
                            "url": "ws://127.0.0.1:8765/api/ws",
                            "ticket": "synthetic-one-time-ticket",
                        },
                    ),
                ),
            )
            self.assertTrue(manager._gateway_attachable(CONTAINER_ID))
            command = manager._run.call_args.args[0]
            self.assertEqual(
                command[-6:],
                [
                    runtime.HERMES_COMMAND,
                    "gateway",
                    "attach",
                    "--json",
                    "--timeout",
                    "2",
                ],
            )
            self.assertNotIn("synthetic-one-time-ticket", repr(command))

            manager._run.return_value.stdout = json.dumps(
                {
                    "state": "ready",
                    "url": "ws://192.168.1.1:8765/api/ws",
                    "ticket": "synthetic-one-time-ticket",
                }
            )
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "violates local policy"
            ):
                manager._gateway_attachable(CONTAINER_ID)

    def test_manager_scrubs_docker_host_and_controls_docker_path(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(
                "os.environ",
                {"DOCKER_HOST": "tcp://bad.invalid", "DOCKER_CONTEXT": "remote"},
            ),
        ):
            manager = self.manager(tmp)
        self.assertEqual(manager.env["DOCKER_CONTEXT"], "desktop-linux")
        self.assertNotIn("DOCKER_HOST", manager.env)
        self.assertEqual(
            manager.env["PATH"].split(os.pathsep),
            [
                str(Path(manager.docker).parent),
                "/usr/sbin",
                "/usr/bin",
                "/sbin",
                "/bin",
            ],
        )
        self.assertIn("OLLAMA_NO_CLOUD", manager.env)

    def test_full_container_id_and_expected_compose_identity_are_required(self) -> None:
        value = inspect_container()
        value["Id"] = "partial"
        with self.assertRaisesRegex(runtime.RuntimeControlError, "full container ID"):
            runtime.validate_container_inspect(value)
        with self.assertRaisesRegex(runtime.RuntimeControlError, "changed"):
            runtime.validate_container_inspect(
                inspect_container(), expected_id="b" * 64
            )
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "immutable image ID changed"
        ):
            runtime.validate_container_inspect(
                inspect_container(), expected_image_id="sha256:" + "c" * 64
            )
        value = inspect_container()
        value["Image"] = "zaur-hermes:dev"
        with self.assertRaisesRegex(
            runtime.RuntimeControlError, "no immutable image ID"
        ):
            runtime.validate_container_inspect(value)

    def test_stale_pid_is_never_signalled_after_identity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._ps_identity = mock.Mock(
                return_value=("different start", ("other",))
            )  # type: ignore[method-assign]
            self.assertFalse(
                manager._terminate_verified_process(9876, ("broker",), "old start")
            )

    def test_process_identity_rejects_foreign_uid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._run = mock.Mock(  # type: ignore[method-assign]
                return_value=mock.Mock(
                    returncode=0,
                    stdout="501 Mon Dec  8 10:11:12 2026 python3 broker\n",
                )
            )
            with mock.patch.object(runtime.os, "getuid", return_value=502):
                self.assertIsNone(manager._ps_identity(9876))

    def test_signal_permission_error_is_reported_as_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._ps_identity = mock.Mock(  # type: ignore[method-assign]
                return_value=("same start", ("broker",))
            )
            with mock.patch.object(runtime.os, "kill", side_effect=PermissionError):
                self.assertFalse(
                    manager._terminate_verified_process(9876, ("broker",), "same start")
                )

    def test_stop_uses_project_service_then_verifies_stopped_container(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            record = runtime.RuntimeRecord(
                CONTAINER_ID, "desktop-linux", IMAGE_ID, 2345, "time", ("broker",)
            )
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._compose = mock.Mock(return_value=mock.Mock(returncode=0))  # type: ignore[method-assign]
            manager._inspect = mock.Mock(
                side_effect=[
                    inspect_container(),
                    {**inspect_container(), "State": {"Running": False}},
                ]
            )  # type: ignore[method-assign]
            manager._gateway_control = mock.Mock(side_effect=[0, 1])  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=False)  # type: ignore[method-assign]
            manager._remove_record = mock.Mock()  # type: ignore[method-assign]
            result = manager._stop_locked(record)
            self.assertIn("stopped", result)
            manager._compose.assert_called_once_with("stop", "hermes", check=False)
            self.assertEqual(manager._inspect.call_count, 2)
            manager._remove_record.assert_called_once_with()

    def test_stop_stale_image_uses_compose_without_executing_guest_code(self) -> None:
        stale = inspect_container()
        stale["Image"] = "sha256:" + ("c" * 64)
        stopped = {**stale, "State": {"Running": False}}
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            record = runtime.RuntimeRecord(
                CONTAINER_ID, "desktop-linux", IMAGE_ID, 2345, "time", ("broker",)
            )
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._compose = mock.Mock(return_value=mock.Mock(returncode=0))  # type: ignore[method-assign]
            manager._inspect = mock.Mock(side_effect=[stale, stopped])  # type: ignore[method-assign]
            manager._gateway_control = mock.Mock()  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=False)  # type: ignore[method-assign]
            manager._find_exact_brokers = mock.Mock(return_value=[])  # type: ignore[method-assign]
            manager._remove_record = mock.Mock()  # type: ignore[method-assign]

            result = manager._stop_locked(record, allow_stale_image=True)

        self.assertIn("stopped", result)
        manager._gateway_control.assert_not_called()
        manager._compose.assert_called_once_with("stop", "hermes", check=False)
        manager._remove_record.assert_called_once_with()

    def test_strict_stop_rejects_stale_image_without_stopping(self) -> None:
        stale = inspect_container()
        stale["Image"] = "sha256:" + ("c" * 64)
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            record = runtime.RuntimeRecord(
                CONTAINER_ID, "desktop-linux", IMAGE_ID, 2345, "time", ("broker",)
            )
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._compose = mock.Mock()  # type: ignore[method-assign]
            manager._inspect = mock.Mock(return_value=stale)  # type: ignore[method-assign]
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "immutable image ID changed"
            ):
                manager._stop_locked(record)
        manager._compose.assert_not_called()

    def test_stop_does_not_signal_pid_when_container_stop_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            record = runtime.RuntimeRecord(
                CONTAINER_ID, "desktop-linux", IMAGE_ID, 2345, "time", ("broker",)
            )
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._compose = mock.Mock(return_value=mock.Mock(returncode=1))  # type: ignore[method-assign]
            manager._inspect = mock.Mock(return_value=inspect_container())  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock()  # type: ignore[method-assign]
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "Compose stop exited"
            ):
                manager._stop_locked(record)
            manager._broker_matches.assert_not_called()

    def test_orphan_container_is_reported_instead_of_claiming_stopped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=None)  # type: ignore[method-assign]
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._require_installed_image = mock.Mock(return_value=IMAGE_ID)  # type: ignore[method-assign]
            manager._inspect = mock.Mock(return_value=inspect_container())  # type: ignore[method-assign]
            self.assertEqual(
                manager.status(), "orphaned-container-running (test-profiles=disabled)"
            )

    def test_missing_container_does_not_hide_orphan_broker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=None)  # type: ignore[method-assign]
            manager._container_id = mock.Mock(return_value=None)  # type: ignore[method-assign]
            manager._find_exact_brokers = mock.Mock(  # type: ignore[method-assign]
                return_value=[(1234, "start", manager._broker_command(CONTAINER_ID))]
            )
            self.assertEqual(manager.status(), "orphaned-broker-running")

            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "broker is still active"
            ):
                manager._stop_locked(None)

    def test_no_container_and_no_broker_is_reported_stopped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._container_id = mock.Mock(return_value=None)  # type: ignore[method-assign]
            manager._find_exact_brokers = mock.Mock(return_value=[])  # type: ignore[method-assign]
            self.assertEqual(
                manager._stop_locked(None), "ZAUR isolated runtime is not running."
            )

    def test_stop_orphan_validates_identity_and_uses_graceful_then_container_stop(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._ensure_state_dir()
            manager._write_image_record(IMAGE_ID)
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._inspect = mock.Mock(
                side_effect=[
                    inspect_container(),
                    {**inspect_container(), "State": {"Running": False}},
                ]
            )  # type: ignore[method-assign]
            manager._gateway_control = mock.Mock(side_effect=[0, 1])  # type: ignore[method-assign]
            manager._compose = mock.Mock(return_value=mock.Mock(returncode=0))  # type: ignore[method-assign]
            manager._remove_record = mock.Mock()  # type: ignore[method-assign]
            self.assertIn("stopped", manager._stop_locked(None))
            self.assertEqual(
                manager._gateway_control.call_args_list,
                [mock.call(CONTAINER_ID, "stop"), mock.call(CONTAINER_ID, "status")],
            )
            manager._compose.assert_called_once_with("stop", "hermes", check=False)

    def test_compose_ps_error_is_not_treated_as_no_container(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:

            def failing_runner(argv: list[str], **_kwargs: object) -> object:
                return runtime.subprocess.CompletedProcess(argv, 1, "", "")

            manager = runtime.RuntimeSupervisor(
                project_root=Path(tmp),
                docker_context="desktop-linux",
                state_dir=Path(tmp) / "state",
                runner=failing_runner,  # type: ignore[arg-type]
                docker_binary="/bin/echo",
            )
            with self.assertRaisesRegex(runtime.RuntimeControlError, "exited 1"):
                manager._container_id()

    def test_build_output_is_bounded_sanitized_and_private(self) -> None:
        real_popen = runtime.subprocess.Popen
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)

            def fake_build(_argv: list[str], **kwargs: object) -> object:
                return real_popen(
                    [
                        runtime.sys.executable,
                        "-c",
                        "import sys; sys.stdout.write('plain\\n\\x1b[31mred\\x1b[0m\\n')",
                    ],
                    **kwargs,
                )

            manager.popen = fake_build  # type: ignore[assignment]
            with mock.patch.object(runtime, "MAX_BUILD_LOG_BYTES", 8):
                code, path, truncated, timed_out = manager._run_logged_build(
                    ["fixed-compose-build"], timeout=3.0
                )
            self.assertEqual(code, 0)
            self.assertFalse(timed_out)
            self.assertTrue(truncated)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            content = path.read_text(encoding="utf-8")
            self.assertIn("truncated", content)
            self.assertNotIn("\x1b", content)

    def test_start_requires_preinstalled_image_before_compose_up(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "verified image identity is missing"
            ):
                manager._require_installed_image()
            manager._ensure_state_dir()
            manager._write_image_record(IMAGE_ID)
            manager._run = mock.Mock(  # type: ignore[method-assign]
                return_value=runtime.subprocess.CompletedProcess(
                    [], 0, IMAGE_ID + "\n", ""
                )
            )
            self.assertEqual(manager._require_installed_image(), IMAGE_ID)
            manager._run.return_value = runtime.subprocess.CompletedProcess(
                [], 0, "sha256:" + "c" * 64 + "\n", ""
            )
            with self.assertRaisesRegex(runtime.RuntimeControlError, "changed after"):
                manager._require_installed_image()

    def test_successful_install_persists_the_immutable_image_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._validate_compose = mock.Mock()  # type: ignore[method-assign]
            manager._run_logged_build = mock.Mock(  # type: ignore[method-assign]
                return_value=(0, Path(tmp) / "build.log", False, False)
            )
            manager._tagged_image_id = mock.Mock(return_value=IMAGE_ID)  # type: ignore[method-assign]
            result = manager.install()
            self.assertIn("image built", result)
            self.assertEqual(manager._read_image_record(), IMAGE_ID)
            self.assertEqual(manager.image_record_path.stat().st_mode & 0o777, 0o600)

    def test_rebuilt_image_removes_only_the_verified_stopped_container(self) -> None:
        stale = inspect_container()
        stale["State"]["Running"] = False  # type: ignore[index]
        stale["Image"] = "sha256:" + ("c" * 64)
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._container_id = mock.Mock(  # type: ignore[method-assign]
                side_effect=(CONTAINER_ID, None)
            )
            manager._inspect = mock.Mock(return_value=stale)  # type: ignore[method-assign]
            manager._compose = mock.Mock(return_value=mock.Mock(returncode=0))  # type: ignore[method-assign]
            manager._retire_container_for_rebuilt_image(IMAGE_ID)
        manager._compose.assert_called_once_with(  # type: ignore[attr-defined]
            "rm", "--force", runtime.SERVICE_NAME
        )

    def test_rebuilt_image_refuses_a_running_stale_container(self) -> None:
        stale = inspect_container()
        stale["Image"] = "sha256:" + ("c" * 64)
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._container_id = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._inspect = mock.Mock(return_value=stale)  # type: ignore[method-assign]
            manager._compose = mock.Mock()  # type: ignore[method-assign]
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "running isolated container"
            ):
                manager._retire_container_for_rebuilt_image(IMAGE_ID)
        manager._compose.assert_not_called()  # type: ignore[attr-defined]

    def test_identity_record_cannot_choose_a_different_process_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._ensure_state_dir()
            manager._write_record(
                runtime.RuntimeRecord(
                    CONTAINER_ID,
                    "desktop-linux",
                    IMAGE_ID,
                    2345,
                    "time",
                    ("/bin/echo", "arbitrary-process"),
                )
            )
            with self.assertRaisesRegex(runtime.RuntimeControlError, "identity record"):
                manager._record()

    def test_identity_record_persists_exactly_one_test_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._ensure_state_dir()
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "time",
                manager._broker_command(CONTAINER_ID),
                runtime.TEST_TOOL_PROFILE,
                None,
            )
            manager._write_record(record)
            self.assertEqual(manager._record(), record)

            invalid = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "time",
                manager._broker_command(CONTAINER_ID),
                runtime.TEST_TOOL_PROFILE,
                runtime.TEST_MEMORY_PROFILE,
            )
            manager._write_record(invalid)
            with self.assertRaisesRegex(runtime.RuntimeControlError, "identity record"):
                manager._record()

    def test_restart_preserves_profile_unless_operator_explicitly_changes_it(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "time",
                manager._broker_command(CONTAINER_ID),
                runtime.TEST_TOOL_PROFILE,
                None,
            )
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._validate_compose = mock.Mock()  # type: ignore[method-assign]
            manager._stop_locked = mock.Mock(return_value="stopped")  # type: ignore[method-assign]
            manager._start_locked = mock.Mock(
                side_effect=lambda: manager._profile_label()
            )  # type: ignore[method-assign]

            self.assertEqual(manager.restart(), "test-tool=calculator")
            self.assertEqual(manager.test_tool_profile, runtime.TEST_TOOL_PROFILE)
            self.assertIsNone(manager.test_memory_profile)
            manager._stop_locked.assert_called_once_with(record, allow_stale_image=True)
            self.assertEqual(manager._validate_compose.call_count, 2)

            manager._stop_locked.reset_mock()
            manager._start_locked.reset_mock(side_effect=True)
            manager._start_locked.side_effect = lambda: manager._profile_label()
            self.assertEqual(
                manager.restart(
                    test_tool_profile=None,
                    test_memory_profile=None,
                    profiles_explicit=True,
                ),
                "test-profiles=disabled",
            )
            self.assertIsNone(manager.test_tool_profile)
            manager._stop_locked.assert_called_once_with(record, allow_stale_image=True)

    def test_status_and_health_report_the_effective_test_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "time",
                manager._broker_command(CONTAINER_ID),
                None,
                runtime.TEST_MEMORY_PROFILE,
            )
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._gateway_attachable = mock.Mock(return_value=True)  # type: ignore[method-assign]
            self.assertEqual(manager.status(), "running (test-memory=sqlite-readonly)")
            self.assertEqual(
                manager.health(),
                "ZAUR isolated runtime and local Ollama are healthy: running (test-memory=sqlite-readonly)",
            )

    def test_orphan_broker_scan_accepts_only_exact_argv_and_current_uid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            exact = shlex.join(manager._broker_command(CONTAINER_ID))

            def matching_runner(argv: list[str], **_kwargs: object) -> object:
                if argv[0] == "/usr/bin/pgrep":
                    return runtime.subprocess.CompletedProcess(argv, 0, "1234\n", "")
                return runtime.subprocess.CompletedProcess(
                    argv, 0, f"{os.getuid()} Mon Dec 8 12:34:56 2026 {exact}\n", ""
                )

            manager._run = matching_runner  # type: ignore[method-assign]
            matches = manager._find_exact_brokers(CONTAINER_ID)
            self.assertEqual(
                matches,
                [
                    (
                        1234,
                        "Mon Dec 8 12:34:56 2026",
                        manager._broker_command(CONTAINER_ID),
                    )
                ],
            )

            wrong = exact.replace(CONTAINER_ID, "b" * 64)

            def wrong_runner(argv: list[str], **_kwargs: object) -> object:
                if argv[0] == "/usr/bin/pgrep":
                    return runtime.subprocess.CompletedProcess(argv, 0, "1234\n", "")
                return runtime.subprocess.CompletedProcess(
                    argv, 0, f"{os.getuid()} Mon Dec 8 12:34:56 2026 {wrong}\n", ""
                )

            manager._run = wrong_runner  # type: ignore[method-assign]
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "unexpected arguments"
            ):
                manager._find_exact_brokers(CONTAINER_ID)

    def test_gateway_exec_uses_fixed_helper_and_exact_container(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._run = mock.Mock(return_value=mock.Mock(returncode=0))  # type: ignore[method-assign]
            manager._start_gateway_exec(CONTAINER_ID)
            argv = manager._run.call_args.args[0]
            self.assertEqual(
                argv[-3:], ["python3", runtime.GATEWAY_SUPERVISOR_SCRIPT, "run"]
            )
            self.assertIn(CONTAINER_ID, argv)
            self.assertIn("--detach", argv)

    def test_runtime_preflight_uses_fixed_helper_and_exact_container(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._run = mock.Mock(  # type: ignore[method-assign]
                return_value=mock.Mock(returncode=0)
            )
            manager._runtime_preflight(CONTAINER_ID)
            argv = manager._run.call_args.args[0]
        self.assertIn(CONTAINER_ID, argv)
        self.assertEqual(
            argv[-2:], [runtime.GATEWAY_SUPERVISOR_SCRIPT, "check-runtime"]
        )

    def test_chat_prompt_is_passed_on_stdin_not_docker_argv(self) -> None:
        prompt = "synthetic private prompt that must not appear in argv"
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._gateway_attachable = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(  # type: ignore[method-assign]
                return_value="/var/lib/zaur/hermes/installs/generation/environments/default/venv/bin/python"
            )
            child = mock.Mock()
            child.wait.return_value = 0
            with mock.patch.object(
                runtime.subprocess,
                "Popen",
                return_value=child,
            ) as launch:
                self.assertEqual(
                    manager.chat(
                        prompt,
                        resume_session="session:synthetic_1",
                        show_session_key=True,
                        metrics_json=True,
                    ),
                    0,
                )
        argv = launch.call_args.args[0]
        options = launch.call_args.kwargs
        self.assertNotIn(prompt, argv)
        self.assertIn("--prompt-stdin", argv)
        resume_index = argv.index("--resume-session")
        self.assertEqual(argv[resume_index + 1], "session:synthetic_1")
        self.assertIn("--show-session-key", argv)
        self.assertIn("--metrics-json", argv)
        self.assertEqual(options["stdin"], runtime.subprocess.PIPE)
        self.assertIn(runtime.CHAT_CANCEL_NONCE_ENV, argv)
        self.assertRegex(
            options["env"][runtime.CHAT_CANCEL_NONCE_ENV],  # type: ignore[index]
            r"^[A-Za-z0-9_-]{40,64}$",
        )
        self.assertNotIn(
            options["env"][runtime.CHAT_CANCEL_NONCE_ENV],  # type: ignore[index]
            argv,
        )
        self.assertEqual(child.communicate.call_args.kwargs["input"], prompt.encode())
        self.assertEqual(
            child.communicate.call_args.kwargs["timeout"],
            runtime.CHAT_TIMEOUT_SECONDS,
        )

    def test_chat_propagates_only_verified_operator_test_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_tool_profile=runtime.TEST_TOOL_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._gateway_attachable = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fake/python")  # type: ignore[method-assign]
            child = mock.Mock()
            child.wait.return_value = 0
            with mock.patch.object(
                runtime.subprocess, "Popen", return_value=child
            ) as launch:
                self.assertEqual(manager.chat("synthetic"), 0)
        argv = launch.call_args.args[0]
        profile_index = argv.index("ZAUR_TEST_TOOL_PROFILE=calculator")
        self.assertEqual(argv[profile_index - 1], "--env")
        self.assertLess(profile_index, argv.index(CONTAINER_ID))
        self.assertNotIn("ZAUR_TEST_MEMORY_PROFILE=sqlite-readonly", argv)

    def test_chat_rejects_malformed_resume_session_before_docker_exec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            with mock.patch.object(runtime.subprocess, "Popen") as launch:
                with self.assertRaisesRegex(
                    runtime.RuntimeControlError, "session key is invalid"
                ):
                    manager.chat("synthetic", resume_session="../private")
        launch.assert_not_called()

    def test_chat_interrupt_is_reported_without_traceback_and_reaped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._gateway_attachable = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fake/python")  # type: ignore[method-assign]
            child = mock.Mock()
            child.poll.return_value = None
            child.wait.return_value = 0
            child.communicate.side_effect = KeyboardInterrupt
            manager._cancel_chat_in_container = mock.Mock(  # type: ignore[method-assign]
                return_value=True
            )
            with mock.patch.object(runtime.subprocess, "Popen", return_value=child):
                with mock.patch("builtins.print") as output:
                    self.assertEqual(manager.chat("synthetic"), 130)
        manager._cancel_chat_in_container.assert_called_once_with(
            CONTAINER_ID, mock.ANY
        )
        child.send_signal.assert_called_once_with(runtime.signal.SIGINT)
        child.wait.assert_called_once_with(timeout=5.0)
        output.assert_called_once_with(
            "Chat de ZAUR cancelado.", file=runtime.sys.stderr, flush=True
        )

    def test_guest_cancel_uses_a_nonce_scoped_fixed_exec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            result = runtime.subprocess.CompletedProcess([], 0, "", "")
            manager._run = mock.Mock(return_value=result)  # type: ignore[method-assign]
            nonce = "x" * 43
            self.assertTrue(manager._cancel_chat_in_container(CONTAINER_ID, nonce))
        argv = manager._run.call_args.args[0]
        kwargs = manager._run.call_args.kwargs
        self.assertIn("--env", argv)
        self.assertIn(runtime.CHAT_CANCEL_NONCE_ENV, argv)
        self.assertNotIn(nonce, argv)
        self.assertEqual(argv[-2], "-c")
        compile(argv[-1], "<cancel-helper>", "exec")
        self.assertIn("os.pidfd_open", argv[-1])
        self.assertIn("signal.pidfd_send_signal", argv[-1])
        self.assertEqual(
            kwargs["env"][runtime.CHAT_CANCEL_NONCE_ENV],  # type: ignore[index]
            nonce,
        )

    def test_guest_cancel_requires_helper_acknowledgement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._run = mock.Mock(  # type: ignore[method-assign]
                return_value=runtime.subprocess.CompletedProcess([], 5, "", "")
            )
            self.assertFalse(manager._cancel_chat_in_container(CONTAINER_ID, "x" * 43))

    def test_guest_cancel_rejects_bad_identity_before_docker_exec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._run = mock.Mock()  # type: ignore[method-assign]
            self.assertFalse(
                manager._cancel_chat_in_container("../container", "x" * 43)
            )
            self.assertFalse(manager._cancel_chat_in_container(CONTAINER_ID, "short"))
        manager._run.assert_not_called()

    def test_memory_review_requires_approved_profile_and_uses_fixed_script(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_memory_profile=runtime.TEST_MEMORY_APPROVED_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fixed/python")  # type: ignore[method-assign]
            manager._run = mock.Mock(
                return_value=mock.Mock(
                    returncode=0,
                    stdout='{"action":"approve","id":"a1b2c3d4","status":"approved"}',
                    stderr="",
                )
            )  # type: ignore[method-assign]

            with mock.patch("builtins.print") as output:
                self.assertEqual(
                    manager.memory_review("approve", "a1b2c3d4", "a" * 64), 0
                )

        argv = manager._run.call_args.args[0]
        self.assertEqual(
            argv[-5:],
            [
                "/fixed/python",
                runtime.MEMORY_ADMIN_SCRIPT,
                "approve",
                "a1b2c3d4",
                "a" * 64,
            ],
        )
        self.assertIn(CONTAINER_ID, argv)
        self.assertEqual(argv[argv.index("--user") + 1], runtime.CONTAINER_UID)
        self.assertNotIn("--privileged", argv)
        self.assertEqual(
            manager._run.call_args.kwargs["timeout"],
            runtime.MEMORY_ADMIN_TIMEOUT_SECONDS,
        )
        output.assert_called_once_with("Memory approved: a1b2c3d4")

    def test_memory_review_rejects_normal_profile_and_untrusted_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_memory_profile=runtime.TEST_MEMORY_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._run = mock.Mock()  # type: ignore[method-assign]
            with self.assertRaisesRegex(runtime.RuntimeControlError, "sqlite-approved"):
                manager.memory_review("pending")
            with self.assertRaisesRegex(
                runtime.RuntimeControlError, "valid pending ID"
            ):
                manager.memory_review("approve", "all")
            with self.assertRaisesRegex(runtime.RuntimeControlError, "preview digest"):
                manager.memory_review("approve", "a1b2c3d4")
            with self.assertRaisesRegex(runtime.RuntimeControlError, "unsupported"):
                manager.memory_review("approval", "a1b2c3d4")
        manager._run.assert_not_called()

    def test_memory_review_accepts_native_rejection_journal_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_memory_profile=runtime.TEST_MEMORY_APPROVED_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fixed/python")  # type: ignore[method-assign]
            manager._run = mock.Mock(
                return_value=mock.Mock(
                    returncode=0,
                    stdout=(
                        '{"action":"reject","id":"a1b2c3d4",'
                        '"status":"rejected","journal":"cleared-or-absent"}'
                    ),
                    stderr="",
                )
            )  # type: ignore[method-assign]

            with mock.patch("builtins.print") as output:
                self.assertEqual(manager.memory_review("reject", "a1b2c3d4"), 0)

        output.assert_called_once_with(
            "Memory rejected: a1b2c3d4 (journal=cleared-or-absent)"
        )

    def test_memory_review_rejects_output_over_limit_or_multiline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_memory_profile=runtime.TEST_MEMORY_APPROVED_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fixed/python")  # type: ignore[method-assign]
            for output, error in (
                ("x" * 8193, "output limit"),
                ("one\ntwo", "invalid result"),
                ('{"action":"pending","count":1,"ids":["BAD"]}', "invalid result"),
                ('{"action":"pending","count":2,"ids":["a1b2c3d4"]}', "invalid result"),
            ):
                manager._run = mock.Mock(
                    return_value=mock.Mock(returncode=0, stdout=output, stderr="")
                )  # type: ignore[method-assign]
                with self.subTest(error=error), mock.patch("builtins.print"):
                    with self.assertRaisesRegex(runtime.RuntimeControlError, error):
                        manager.memory_review("pending")
            manager._run = mock.Mock(
                return_value=mock.Mock(
                    returncode=0,
                    stdout=(
                        '{"action":"reject","id":"a1b2c3d4",'
                        '"status":"rejected","journal":"unknown"}'
                    ),
                    stderr="",
                )
            )  # type: ignore[method-assign]
            with mock.patch("builtins.print"):
                with self.assertRaisesRegex(
                    runtime.RuntimeControlError, "invalid result"
                ):
                    manager.memory_review("reject", "a1b2c3d4")

    def test_memory_preview_is_validated_and_terminal_escaped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_memory_profile=runtime.TEST_MEMORY_APPROVED_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fixed/python")  # type: ignore[method-assign]
            response = {
                "action": "preview",
                "id": "a1b2c3d4",
                "digest": "b" * 64,
                "summary": "synthetic preview",
                "operation": "add",
                "target": "memory",
                "contents": ["\u001b[31mSYNTHETIC\u001b[0m"],
            }
            manager._run = mock.Mock(
                return_value=mock.Mock(
                    returncode=0, stdout=json.dumps(response), stderr=""
                )
            )  # type: ignore[method-assign]
            with mock.patch("builtins.print") as output:
                self.assertEqual(manager.memory_review("preview", "a1b2c3d4"), 0)
        rendered = output.call_args.args[0]
        self.assertIn("\\u001b", rendered)
        self.assertNotIn("\x1b", rendered)

    def test_memory_preview_accepts_exact_patch_and_remove_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = self.manager(tmp)
            manager._locked = mock.Mock(return_value=nullcontext())  # type: ignore[method-assign]
            record = runtime.RuntimeRecord(
                CONTAINER_ID,
                "desktop-linux",
                IMAGE_ID,
                2345,
                "start",
                manager._broker_command(CONTAINER_ID),
                test_memory_profile=runtime.TEST_MEMORY_APPROVED_PROFILE,
            )
            manager._validate_context = mock.Mock()  # type: ignore[method-assign]
            manager._record = mock.Mock(return_value=record)  # type: ignore[method-assign]
            manager._broker_matches = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._validated_container = mock.Mock(return_value=CONTAINER_ID)  # type: ignore[method-assign]
            manager._probe = mock.Mock(return_value=True)  # type: ignore[method-assign]
            manager._resolve_chat_python = mock.Mock(return_value="/fixed/python")  # type: ignore[method-assign]

            for operation, after in (
                ("patch", "preferencia actualizada"),
                ("remove", None),
            ):
                response = {
                    "action": "preview",
                    "id": "a1b2c3d4",
                    "digest": "b" * 64,
                    "summary": "synthetic destructive preview",
                    "operation": operation,
                    "target": "user",
                    "before": "preferencia previa",
                    "after": after,
                }
                manager._run = mock.Mock(
                    return_value=mock.Mock(
                        returncode=0, stdout=json.dumps(response), stderr=""
                    )
                )  # type: ignore[method-assign]
                with self.subTest(operation=operation), mock.patch("builtins.print"):
                    self.assertEqual(manager.memory_review("preview", "a1b2c3d4"), 0)


if __name__ == "__main__":
    unittest.main()
