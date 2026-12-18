from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHECKER_SPEC = spec_from_file_location(
    "check_hermes_runtime_artifacts", ROOT / "scripts/check_hermes_runtime_artifacts.py"
)
if CHECKER_SPEC is None or CHECKER_SPEC.loader is None:
    raise RuntimeError("could not load the Hermes runtime artifact checker")
CHECKER_MODULE = module_from_spec(CHECKER_SPEC)
CHECKER_SPEC.loader.exec_module(CHECKER_MODULE)
RuntimeArtifactError = CHECKER_MODULE.RuntimeArtifactError
validate_runtime_artifacts = CHECKER_MODULE.validate_runtime_artifacts
PRUNE_SPEC = spec_from_file_location(
    "prune_hermes_runtime", ROOT / "scripts/prune_hermes_runtime.py"
)
if PRUNE_SPEC is None or PRUNE_SPEC.loader is None:
    raise RuntimeError("could not load the Hermes runtime pruning tool")
PRUNE_MODULE = module_from_spec(PRUNE_SPEC)
PRUNE_SPEC.loader.exec_module(PRUNE_MODULE)
prune_locked_runtime = PRUNE_MODULE.prune_locked_runtime
PREFLIGHT_SPEC = spec_from_file_location(
    "check_compose_smoke_preflight", ROOT / "scripts/check_compose_smoke_preflight.py"
)
if PREFLIGHT_SPEC is None or PREFLIGHT_SPEC.loader is None:
    raise RuntimeError("could not load the Compose smoke preflight checker")
PREFLIGHT_MODULE = module_from_spec(PREFLIGHT_SPEC)
PREFLIGHT_SPEC.loader.exec_module(PREFLIGHT_MODULE)
SmokePreflightError = PREFLIGHT_MODULE.SmokePreflightError
check_preflight = PREFLIGHT_MODULE.check_preflight


class DockerRuntimeLayoutTests(unittest.TestCase):
    def test_python_venv_bootstrap_is_installed_only_in_builder(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        runtime_base, builder = dockerfile.split(
            "FROM runtime-base AS hermes-builder", maxsplit=1
        )
        self.assertNotIn(
            "python3-venv",
            runtime_base,
            "runtime uses prebuilt Hermes interpreters and must not ship pip wheels",
        )
        self.assertIn("python3-venv", builder)

    def test_docker_context_excludes_local_engine_venv_but_keeps_sources(self) -> None:
        patterns = [
            line.strip()
            for line in (ROOT / ".dockerignore")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertIn("engine/.venv/", patterns)
        self.assertIn("/engine/**/node_modules/", patterns)

        def is_ignored(relative_path: str) -> bool:
            ignored = False
            for pattern in patterns:
                negated = pattern.startswith("!")
                directory = (pattern[1:] if negated else pattern).rstrip("/")
                if relative_path == directory or relative_path.startswith(
                    f"{directory}/"
                ):
                    ignored = not negated
            return ignored

        self.assertTrue(
            is_ignored("engine/.venv/bin/python"),
            "the local engine virtualenv must be excluded from the Docker context",
        )
        self.assertTrue(
            is_ignored("engine/ui-tui/node_modules/undici"),
            "all nested installed Node dependencies, including unlisted workspaces, must be excluded",
        )
        self.assertFalse(
            is_ignored("engine/gateway/run.py"),
            "runtime source files must remain in the Docker context",
        )
        tracked_site = subprocess.run(
            ["git", "ls-files", "--", "engine/website"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        self.assertEqual(
            tracked_site,
            "",
            "the promotional website is intentionally removed from the vendored tree",
        )

    def test_runtime_stage_copies_filtered_install_without_source_tree(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        stages = dockerfile.split("FROM runtime-base AS runtime", maxsplit=1)
        self.assertEqual(
            len(stages), 2, "Dockerfile must define a final runtime target"
        )

        builder, runtime = stages
        self.assertIn("COPY --chown=10001:10001 engine/ /opt/zaur/engine/", builder)
        self.assertIn(
            "ENV UV_PYTHON_INSTALL_DIR=/var/lib/zaur/hermes/tools/uv-bootstrap-python",
            builder,
            "the PM runtime Python target must survive builder-stage removal and volume seeding",
        )
        self.assertIn(
            "UV_CACHE_DIR=/var/lib/zaur/cache/uv",
            builder,
            "uv bootstrap cache must use writable ZAUR builder state, not the service home",
        )
        self.assertNotIn("UV_PYTHON_INSTALL_DIR", runtime)
        self.assertIn(
            "COPY --chown=10001:10001 scripts/stage_hermes_payload.py /opt/zaur/scripts/stage_hermes_payload.py",
            builder,
        )
        self.assertNotIn("stage_hermes_payload.py", runtime)
        self.assertIn(
            "COPY --from=hermes-builder --chown=10001:10001 /opt/hermes-agent/ /opt/hermes-agent/",
            runtime,
        )
        self.assertNotIn("engine/ /opt/zaur/engine/", runtime)
        self.assertNotIn("/opt/zaur/engine", runtime)
        self.assertNotIn("COPY --from=hermes-builder /opt/zaur/engine", runtime)

    def test_runtime_stage_copies_synthetic_pm_state_for_a_new_data_volume(
        self,
    ) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        runtime = dockerfile.split("FROM runtime-base AS runtime", maxsplit=1)[1]
        self.assertIn(
            "COPY --from=hermes-builder --chown=10001:10001 /var/lib/zaur/hermes/tools/ /opt/zaur/hermes-runtime/tools/",
            runtime,
        )
        self.assertIn(
            "COPY --from=hermes-builder --chown=10001:10001 /var/lib/zaur/hermes/installs/ /opt/zaur/hermes-runtime/installs/",
            runtime,
        )
        self.assertIn("scripts/check_hermes_runtime_artifacts.py", runtime)
        self.assertIn(
            "COPY --chown=10001:10001 scripts/macos/stdio_ollama_bridge.py /opt/zaur/scripts/macos/stdio_ollama_bridge.py",
            runtime,
        )
        self.assertIn(
            "COPY --chown=10001:10001 scripts/macos/isolated_gateway_supervisor.py /opt/zaur/scripts/macos/isolated_gateway_supervisor.py",
            runtime,
        )
        self.assertIn(
            "COPY --chown=10001:10001 scripts/zaur_live_chat.py /opt/zaur/scripts/zaur_live_chat.py",
            runtime,
        )
        self.assertIn(
            "COPY --chown=10001:10001 scripts/macos/zaur_memory_admin.py /opt/zaur/scripts/zaur_memory_admin.py",
            runtime,
        )
        self.assertNotIn(
            "COPY --from=hermes-builder --chown=10001:10001 /var/lib/zaur/hermes/ /var/lib/zaur/hermes/",
            runtime,
        )

    def test_locked_runtime_artifacts_are_immutable_and_separate_from_state(
        self,
    ) -> None:
        """The locked runtime must not put executable trees in the writable state volume."""
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        runtime = dockerfile.split("FROM runtime-base AS runtime", maxsplit=1)[1]
        hermes_service = compose.split("  hermes:\n", maxsplit=1)[1].split(
            "  backup:\n", maxsplit=1
        )[0]

        self.assertIn("HERMES_RUNTIME_PROFILE: zaur-locked", hermes_service)
        self.assertIn("HERMES_RUNTIME_ROOT: /opt/zaur/hermes-runtime", hermes_service)
        self.assertIn("HERMES_HOME: /var/lib/zaur/hermes", hermes_service)
        self.assertIn("- zaur_data:/var/lib/zaur/hermes", hermes_service)
        self.assertIn("read_only: true", hermes_service)
        self.assertIn("/opt/zaur/hermes-runtime", runtime)
        self.assertNotIn(" /var/lib/zaur/hermes/tools/\n", runtime)
        self.assertNotIn(" /var/lib/zaur/hermes/installs/\n", runtime)
        self.assertNotIn("/opt/zaur/hermes-runtime:", hermes_service)

    def test_container_entrypoint_tightens_private_runtime_state_permissions(
        self,
    ) -> None:
        entrypoint = (ROOT / "scripts/container-entrypoint.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn('"$HERMES_HOME/pending/memory"', entrypoint)
        self.assertIn("chmod 0700", entrypoint)
        self.assertIn(
            "find \"$HERMES_HOME/pending\" -type f -name '*.json'", entrypoint
        )
        self.assertIn("chmod 0600", entrypoint)
        self.assertIn('"$XDG_STATE_HOME" != "$HERMES_HOME/state"', entrypoint)
        self.assertIn("runtime-state/installs/$runtime_install_key", entrypoint)
        self.assertIn(
            'install -d -m 0700 "$runtime_state/locks" "$runtime_state/leases"',
            entrypoint,
        )

    def test_locked_runtime_does_not_build_or_ship_the_hermes_webapp(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        staging = (ROOT / "scripts/stage_hermes_payload.py").read_text(encoding="utf-8")
        config = (ROOT / "config/hermes.yaml").read_text(encoding="utf-8")
        policy = (ROOT / "engine/hermes_cli/main.py").read_text(encoding="utf-8")

        self.assertNotIn("webapp_build", dockerfile)
        self.assertNotIn("apps/desktop/dist-webapp", dockerfile)
        self.assertIn('"apps/desktop"', staging)
        self.assertIn("webapp:\n  enabled: false", config)
        self.assertIn("compression:\n  enabled: false", config)
        self.assertIn('command in {"serve", "webapp", "desktop", "gui"}', policy)
        self.assertIn(
            "test ! -e /opt/hermes-agent/apps/desktop/dist-webapp",
            (ROOT / "scripts/compose-smoke.sh").read_text(encoding="utf-8"),
        )

    def test_compose_smoke_checks_filtered_runtime_image(self) -> None:
        smoke = (ROOT / "scripts/compose-smoke.sh").read_text(encoding="utf-8")
        for expected in (
            "test ! -e /opt/zaur/engine",
            "test -f /opt/hermes-agent/zaur-runtime-payload.json",
            "test ! -e /opt/hermes-agent/apps/desktop",
            "test ! -e /opt/hermes-agent/apps/shared",
            "test ! -e /opt/hermes-agent/plugins/platforms/photon",
            "test ! -e /opt/hermes-agent/scripts/whatsapp-bridge",
            "test ! -e /opt/hermes-agent/ui-tui",
            "test ! -e /opt/hermes-agent/web",
            "test ! -e /opt/hermes-agent/website",
            "docker volume ls --format '{{.Name}}'",
            'docker ps -aq --filter "label=com.docker.compose.project=${PROJECT_NAME}"',
            'docker network ls --filter "label=com.docker.compose.project=${PROJECT_NAME}"',
            "scripts/check_compose_smoke_preflight.py",
            "python3 /opt/zaur/scripts/check_hermes_runtime_artifacts.py",
        ):
            self.assertIn(expected, smoke)
        preflight = smoke.index("scripts/check_compose_smoke_preflight.py")
        network_preflight = smoke.index(
            'docker network ls --filter "label=com.docker.compose.project=${PROJECT_NAME}"'
        )
        up_attempt = smoke.index("SMOKE_UP_IN_PROGRESS=true", preflight)
        compose_up = smoke.index('"${COMPOSE[@]}" up --detach --no-build')
        owns_project = smoke.index("SMOKE_OWNS_PROJECT=true", compose_up)
        up_finished = smoke.index("SMOKE_UP_IN_PROGRESS=false", owns_project)
        self.assertLess(preflight, compose_up)
        self.assertLess(network_preflight, preflight)
        self.assertLess(preflight, up_attempt)
        self.assertLess(up_attempt, compose_up)
        self.assertLess(compose_up, owns_project)
        self.assertLess(owns_project, up_finished)
        self.assertNotIn(
            "logs", smoke.split("failure() {", maxsplit=1)[1].split("}", maxsplit=1)[0]
        )
        cleanup = smoke.split("cleanup() {\n", maxsplit=1)[1].split(
            "\n}\ntrap cleanup EXIT", maxsplit=1
        )[0]
        self.assertIn(
            '[[ "$START_FOR_CI" == true && ( "$SMOKE_OWNS_PROJECT" == true || "$SMOKE_UP_IN_PROGRESS" == true ) ]]',
            cleanup,
        )
        self.assertIn('[[ "$status" -ne 0 && "$SMOKE_OWNS_PROJECT" == true ]]', cleanup)
        self.assertIn("down --volumes --remove-orphans", cleanup)
        self.assertIn("project resources may remain", cleanup)
        startup_failure = smoke.split("startup_failure() {", maxsplit=1)[1].split(
            "}", maxsplit=1
        )[0]
        self.assertIn("without reading logs", startup_failure)
        self.assertNotIn("preflight refused", startup_failure)

    def test_hermes_runtime_recipe_does_not_package_photon_sidecar(self) -> None:
        """The optional Photon SDKs stay in source and out of runtime layers."""
        dockerfile = (ROOT / "engine/Dockerfile").read_text(encoding="utf-8")
        self.assertNotIn("plugins/platforms/photon/sidecar/", dockerfile)
        self.assertNotIn("npm ci --no-audit --fetch-retries=5", dockerfile)

    def test_smoke_preflight_accepts_only_an_empty_generated_project(self) -> None:
        project = "zaur-smoke-fixture"
        config = {
            "name": project,
            "volumes": {
                "zaur_data": {"name": f"{project}_zaur_data"},
                "zaur_config": {"name": f"{project}_zaur_config"},
                "zaur_credentials": {"name": f"{project}_zaur_credentials"},
            },
        }
        self.assertIsNone(check_preflight(config, project, [], [], []))

    def test_smoke_preflight_rejects_each_existing_volume_and_project_container(
        self,
    ) -> None:
        project = "zaur-smoke-fixture"
        config = {
            "name": project,
            "volumes": {
                "zaur_data": {"name": f"{project}_zaur_data"},
                "zaur_config": {"name": f"{project}_zaur_config"},
                "zaur_credentials": {"name": f"{project}_zaur_credentials"},
            },
        }
        for volume in config["volumes"].values():
            with (
                self.subTest(volume=volume["name"]),
                self.assertRaisesRegex(SmokePreflightError, "volumes already exist"),
            ):
                check_preflight(config, project, [volume["name"]], [], [])
        with self.assertRaisesRegex(SmokePreflightError, "containers already exist"):
            check_preflight(config, project, [], ["synthetic-container-id"], [])
        with self.assertRaisesRegex(SmokePreflightError, "networks already exist"):
            check_preflight(config, project, [], [], ["synthetic-network-id"])

    def test_smoke_preflight_rejects_project_mismatch_and_external_volumes(
        self,
    ) -> None:
        project = "zaur-smoke-fixture"
        config = {
            "name": project,
            "volumes": {"zaur_data": {"name": f"{project}_zaur_data"}},
        }
        with self.assertRaisesRegex(SmokePreflightError, "project name does not match"):
            check_preflight(config, "different-project", [], [], [])
        config["volumes"]["zaur_data"]["external"] = True
        with self.assertRaisesRegex(SmokePreflightError, "must be owned"):
            check_preflight(config, project, [], [], [])

    def _make_runtime_artifacts(
        self,
        root: Path,
        *,
        include_node: bool = True,
        include_uv: bool = True,
        include_pip: bool = True,
    ) -> tuple[Path, Path, Path, Path, Path]:
        home = root / "var/lib/zaur/hermes"
        install_root = root / "opt/hermes-agent"
        user_launcher = root / "home/zaur/.local/bin/hermes"
        tools = home / "tools"
        python_entry = tools / "python-3.14"
        node_entry = tools / "node-22"
        uv_entry = tools / "uv-0.13.5-linux-x86_64/uv"
        artifact_paths = [python_entry / "bin/python3"]
        if include_uv:
            artifact_paths.append(uv_entry)
        for path in artifact_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            path.chmod(0o755)
        packages = {"python": {"entry": "python-3.14"}}
        if include_uv:
            packages["uv"] = {"entry": "uv-0.13.5-linux-x86_64"}
            bootstrap = tools / "uv-bootstrap-python/cpython-3.14"
            bootstrap.mkdir(parents=True)
            (bootstrap / "python3").write_text("synthetic\n", encoding="utf-8")
            if include_pip:
                bootstrap_pip = bootstrap / "lib/python3.14/site-packages/pip"
                bootstrap_pip.mkdir(parents=True)
                (bootstrap_pip / "__init__.py").write_text(
                    "# fixture\n", encoding="utf-8"
                )
                (
                    bootstrap / "lib/python3.14/site-packages/pip-26.2.2.dist-info"
                ).mkdir()
                (bootstrap / "lib/python3.14/ensurepip/_bundled").mkdir(parents=True)
                (bootstrap / "lib/python3.14/ensurepip/_bundled/pip.whl").write_bytes(
                    b"synthetic\n"
                )
                (bootstrap / "bin").mkdir()
                for name in ("pip", "pip3"):
                    path = bootstrap / "bin" / name
                    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                    path.chmod(0o755)
        if include_pip:
            python_root = tools / "python-3.14"
            pip_root = python_root / "lib/python3.14/site-packages/pip"
            pip_root.mkdir(parents=True)
            (pip_root / "__init__.py").write_text("# fixture\n", encoding="utf-8")
            (python_root / "lib/python3.14/site-packages/pip-26.2.2.dist-info").mkdir()
            ensurepip = python_root / "lib/python3.14/ensurepip"
            (ensurepip / "_bundled").mkdir(parents=True)
            (ensurepip / "_bundled/pip.whl").write_bytes(b"synthetic\n")
            for name in ("pip", "pip3", "pip3.14"):
                path = python_root / "bin" / name
                path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                path.chmod(0o755)
        if include_node:
            node_entry.mkdir(parents=True)
            packages["node"] = {"entry": "node-22"}
        tools.mkdir(parents=True, exist_ok=True)
        (tools / "facts.json").write_text(
            json.dumps(
                {
                    "schema": 1,
                    # The PM facts contain only artifacts actually installed. A runtime
                    # profile omission is represented by absence, never an empty/fake entry.
                    "packages": packages,
                }
            ),
            encoding="utf-8",
        )

        install_root.mkdir(parents=True)
        user_launcher.parent.mkdir(parents=True)
        for path in (
            install_root / ".zaur-vendor.json",
            install_root / "zaur-runtime-payload.json",
            install_root / "install-stamp.json",
        ):
            path.write_text("{}\n", encoding="utf-8")
        for path in (install_root / ".hermes/bin/hermes", user_launcher):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            path.chmod(0o755)

        install_key = hashlib.sha256(
            str(install_root.resolve()).encode("utf-8")
        ).hexdigest()[:16]
        state = home / "installs" / install_key
        environment = state / "environments/0123456789abcdef/venv"
        (environment / "bin").mkdir(parents=True)
        (environment / "pyvenv.cfg").write_text(
            "home = /pinned/python\n", encoding="utf-8"
        )
        python = environment / "bin/python"
        python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        python.chmod(0o755)
        (state / "facts.json").write_text(
            json.dumps(
                {
                    "schema": 1,
                    "packages": {"venv": {"environment": str(environment)}},
                }
            ),
            encoding="utf-8",
        )
        pm_generation = state / "pm-runtime/generations/abcdef0123456789"
        (pm_generation / "bin").mkdir(parents=True)
        pm_python = pm_generation / "bin/python"
        pm_python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        pm_python.chmod(0o755)
        pm_marker = pm_generation / "pm-runtime.json"
        pm_marker.write_text("{}\n", encoding="utf-8")
        (state / "pm-runtime/selected.json").write_text(
            json.dumps({"generation": "generations/abcdef0123456789"}), encoding="utf-8"
        )
        return home, install_root, user_launcher, node_entry, pm_marker

    def test_runtime_artifact_checker_accepts_a_seeded_synthetic_home(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(Path(directory))
            )
            self.assertEqual(
                validate_runtime_artifacts(home, install_root, user_launcher), 3
            )

    def test_runtime_artifact_checker_rejects_a_missing_optional_tool_entry(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, node_entry, _pm_marker = (
                self._make_runtime_artifacts(Path(directory))
            )
            node_entry.rmdir()
            with self.assertRaisesRegex(RuntimeArtifactError, "node.*missing"):
                validate_runtime_artifacts(home, install_root, user_launcher)

    def test_zaur_locked_checker_rejects_node_npm_and_pnpm_facts(self) -> None:
        """Hermes' default profile remains intact; ZAUR locked rejects JS toolchains."""
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(Path(directory))
            )
            facts_path = home / "tools/facts.json"
            facts = json.loads(facts_path.read_text(encoding="utf-8"))
            for name in ("npm", "pnpm"):
                entry_name = f"{name}-12"
                (home / "tools" / entry_name).mkdir()
                facts["packages"][name] = {"entry": entry_name}
            facts_path.write_text(json.dumps(facts), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeArtifactError, "node|npm|pnpm"):
                validate_runtime_artifacts(
                    home,
                    install_root,
                    user_launcher,
                    runtime_profile="zaur-locked",
                )

    def test_zaur_locked_checker_rejects_uv_and_installer_python(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(Path(directory), include_node=False)
            )
            with self.assertRaisesRegex(RuntimeArtifactError, "uv"):
                validate_runtime_artifacts(
                    home, install_root, user_launcher, runtime_profile="zaur-locked"
                )

    def test_zaur_locked_checker_rejects_pip_without_uv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(
                    Path(directory), include_node=False, include_uv=False
                )
            )
            with self.assertRaisesRegex(RuntimeArtifactError, "pip"):
                validate_runtime_artifacts(
                    home, install_root, user_launcher, runtime_profile="zaur-locked"
                )

    def test_zaur_locked_checker_accepts_honest_facts_without_node_npm_or_pnpm(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(
                    Path(directory),
                    include_node=False,
                    include_uv=False,
                    include_pip=False,
                )
            )
            packages = json.loads(
                (home / "tools/facts.json").read_text(encoding="utf-8")
            )["packages"]
            self.assertEqual(set(packages), {"python"})
            self.assertEqual(
                validate_runtime_artifacts(
                    home,
                    install_root,
                    user_launcher,
                    runtime_profile="zaur-locked",
                ),
                1,
            )

    def test_zaur_locked_checker_rejects_untracked_toolchain_bytes(self) -> None:
        """Omitting PM facts must not hide a leftover executable tree in the image."""
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(
                    Path(directory),
                    include_node=False,
                    include_uv=False,
                    include_pip=False,
                )
            )
            for name in (
                "node-22",
                "npm-12",
                "pnpm-12",
                "uv-0.13.5-linux-x86_64",
            ):
                entry = home / "tools" / name
                entry.mkdir(exist_ok=True)
                (entry / "tool-fixture").write_text("synthetic\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeArtifactError, "node|npm|pnpm"):
                validate_runtime_artifacts(
                    home,
                    install_root,
                    user_launcher,
                    runtime_profile="zaur-locked",
                )

    def test_locked_pruner_removes_build_toolchains_and_preserves_python(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(Path(directory))
            )
            tools = home / "tools"
            facts_path = tools / "facts.json"
            facts = json.loads(facts_path.read_text(encoding="utf-8"))
            for name in ("npm", "pnpm"):
                entry_name = f"{name}-12"
                (tools / entry_name).mkdir()
                facts["packages"][name] = {"entry": entry_name}
            facts_path.write_text(json.dumps(facts), encoding="utf-8")

            removed = prune_locked_runtime(home)

            self.assertCountEqual(
                removed,
                (
                    "node-22",
                    "npm-12",
                    "pnpm-12",
                    "uv-0.13.5-linux-x86_64",
                ),
            )
            cleaned_facts = json.loads(facts_path.read_text(encoding="utf-8"))
            self.assertEqual(set(cleaned_facts["packages"]), {"python"})
            self.assertTrue((tools / "python-3.14/bin/python3").is_file())
            python_root = tools / "python-3.14"
            self.assertFalse(
                (python_root / "lib/python3.14/site-packages/pip").exists()
            )
            self.assertFalse(
                (
                    python_root / "lib/python3.14/site-packages/pip-26.2.2.dist-info"
                ).exists()
            )
            self.assertFalse((python_root / "lib/python3.14/ensurepip").exists())
            self.assertFalse(any((python_root / "bin").glob("pip*")))
            self.assertTrue(
                (tools / "uv-bootstrap-python/cpython-3.14/python3").is_file()
            )
            self.assertFalse(
                (
                    tools
                    / "uv-bootstrap-python/cpython-3.14/lib/python3.14/site-packages/pip"
                ).exists()
            )
            install_key = next((home / "installs").iterdir()).name
            install_state = home / "installs" / install_key
            self.assertEqual(
                (install_state / "locks").readlink(),
                Path(
                    f"/var/lib/zaur/hermes/runtime-state/installs/{install_key}/locks"
                ),
            )
            self.assertEqual(
                (install_state / "leases").readlink(),
                Path(
                    f"/var/lib/zaur/hermes/runtime-state/installs/{install_key}/leases"
                ),
            )
            self.assertEqual(
                validate_runtime_artifacts(
                    home,
                    install_root,
                    user_launcher,
                    runtime_profile="zaur-locked",
                ),
                1,
            )

    def test_locked_pruner_refuses_toolchain_entries_that_escape_store(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, _install_root, _user_launcher, _node_entry, _pm_marker = (
                self._make_runtime_artifacts(Path(directory))
            )
            facts_path = home / "tools/facts.json"
            facts = json.loads(facts_path.read_text(encoding="utf-8"))
            facts["packages"]["node"]["entry"] = "../outside"
            facts_path.write_text(json.dumps(facts), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unsafe"):
                prune_locked_runtime(home)

    def test_runtime_artifact_checker_rejects_an_incomplete_selected_pm_runtime(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home, install_root, user_launcher, _node_entry, pm_marker = (
                self._make_runtime_artifacts(Path(directory))
            )
            pm_marker.unlink()
            with self.assertRaisesRegex(
                RuntimeArtifactError, "PM runtime marker is missing"
            ):
                validate_runtime_artifacts(home, install_root, user_launcher)


if __name__ == "__main__":
    unittest.main()
