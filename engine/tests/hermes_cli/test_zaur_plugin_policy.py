"""Locked-profile regressions for plugin and model-provider import boundaries."""

from __future__ import annotations

import sys
from pathlib import Path

import hermes_yaml as yaml
import pytest

from hermes_cli.plugins import LoadedPlugin, PluginManager, PluginManifest, _log_zaur_plugin_runtime_audit
from hermes_cli.plugins_ledger import PluginRegistration


LOCKED_CONFIG = {
    "zaur": {"security_profile": "locked-v1"},
    "model": {
        "provider": "custom",
        "base_url": "http://127.0.0.1:11434/v1",
    },
    "fallback_providers": [],
    "plugins": {"enabled": []},
}


def _write_plugin(directory: Path, *, name: str, kind: str, marker: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "plugin.yaml").write_text(
        yaml.safe_dump({"name": name, "kind": kind, "version": "0.1.0"}),
        encoding="utf-8",
    )
    (directory / "__init__.py").write_text(
        f"from pathlib import Path\nmarker = Path({str(marker)!r})\n"
        "marker.parent.mkdir(parents=True, exist_ok=True)\nmarker.write_text('imported')\n"
        "def register(ctx):\n    pass\n",
        encoding="utf-8",
    )


def _write_config(
    home: Path,
    *,
    enabled: list[str] | None = None,
    disabled: list[str] | None = None,
    model: dict | None = None,
    fallback_providers: list[str] | None = None,
) -> None:
    home.mkdir(parents=True, exist_ok=True)
    config = {
        **LOCKED_CONFIG,
        "model": model or LOCKED_CONFIG["model"],
        "fallback_providers": (
            LOCKED_CONFIG["fallback_providers"]
            if fallback_providers is None
            else fallback_providers
        ),
        "plugins": {"enabled": enabled or [], "disabled": disabled or []},
    }
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")


@pytest.mark.parametrize(
    ("enabled", "expected_imports"),
    [
        ([], set()),
        (["approved-backend"], {"backend"}),
        (["approved-backend", "blocked-user-plugin"], {"backend", "user"}),
    ],
)
def test_locked_plugin_manager_requires_exact_allowlist_before_import(
    tmp_path, monkeypatch, caplog, enabled: list[str], expected_imports: set[str]
):
    from hermes_cli import plugins as plugins_mod

    home = tmp_path / "home"
    bundled = tmp_path / "bundled"
    _write_config(home, enabled=enabled)

    imported = tmp_path / "imported"
    _write_plugin(
        bundled / "approved-backend",
        name="approved-backend",
        kind="backend",
        marker=imported / "backend",
    )
    _write_plugin(
        bundled / "blocked-backend",
        name="blocked-backend",
        kind="backend",
        marker=imported / "blocked-backend",
    )
    _write_plugin(
        bundled / "platforms" / "blocked-platform",
        name="blocked-platform",
        kind="platform",
        marker=imported / "platform",
    )
    _write_plugin(
        home / "plugins" / "blocked-user-plugin",
        name="blocked-user-plugin",
        kind="standalone",
        marker=imported / "user",
    )
    entrypoint = PluginManifest(
        name="blocked-entrypoint",
        key="blocked-entrypoint",
        source="entrypoint",
        path="fixture_plugin:register",
        kind="standalone",
    )

    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(plugins_mod, "get_bundled_plugins_dir", lambda: bundled)
    manager = PluginManager()
    monkeypatch.setattr(manager, "_scan_entry_points", lambda: [entrypoint])
    with caplog.at_level("INFO", logger="hermes_cli.plugins"):
        manager.discover_and_load()

    assert (imported / "backend").exists() is ("backend" in expected_imports)
    assert not (imported / "blocked-backend").exists()
    assert not (imported / "platform").exists()
    assert (imported / "user").exists() is ("user" in expected_imports)
    assert manager._plugins["blocked-backend"].enabled is False
    assert manager._plugins["blocked-backend"].error
    assert manager._plugins["platforms/blocked-platform"].enabled is False
    assert manager._plugins["platforms/blocked-platform"].error
    assert manager._plugins["blocked-user-plugin"].enabled is ("user" in expected_imports)
    assert manager._plugins["blocked-entrypoint"].enabled is False
    approved_plugin = manager._plugins["approved-backend"]
    assert approved_plugin.imported is ("backend" in expected_imports)
    assert approved_plugin.initialized is ("backend" in expected_imports)
    for denied_key in ("blocked-backend", "platforms/blocked-platform", "blocked-entrypoint"):
        assert manager._plugins[denied_key].imported is False
        assert manager._plugins[denied_key].initialized is False
    assert "ZAUR plugin runtime audit" in caplog.text
    assert "discovered=" in caplog.text and "registered_tools=" in caplog.text


def test_locked_plugin_runtime_audit_counts_observed_categories_without_values(caplog, tmp_path):
    secret_name = "synthetic-private-plugin"
    secret_value = "synthetic-private-route-token"
    manifest = PluginManifest(
        name=secret_name,
        key=secret_name,
        source="bundled",
        kind="backend",
        requires_plugins=[{"id": secret_value}],
        python_dependencies=[secret_value, "another-private-package"],
    )
    deferred = LoadedPlugin(
        manifest=manifest, enabled=True, deferred=True, imported=True, initialized=False,
    )
    failed = LoadedPlugin(
        manifest=PluginManifest(name="other-private-name", source="user", kind="standalone"),
        imported=True, initialized=False, load_failed=True,
    )
    initialized = LoadedPlugin(
        manifest=PluginManifest(name="third-private-name", source="entrypoint", kind="standalone"),
        imported=True, initialized=True,
    )
    manager = PluginManager(scope_key=str(tmp_path), owner_home=tmp_path)
    manager._plugins = {
        secret_name: deferred,
        "other-private-key": failed,
        "third-private-key": initialized,
    }

    kinds = (
        "tool", "hook", "middleware", "command", "cli_command", "approval_transport", "skill",
        "web_search_provider", "context_engine", "context_reference", "platform", "slack_action_handler",
        "rpc_method", "portable_mcp", "automation_blueprint", "auxiliary_task", "system_prompt_section",
        "locale", "session_env", "background_task", "on_unload", "unclassified-private-kind",
    )
    manager._ownership_ledger = {
        secret_name: [
            PluginRegistration(kind=kind, key=secret_value, release=lambda: None, plugin_key=secret_name)
            for kind in kinds
        ],
    }
    manager._platform_handler_factories = {
        secret_value: [(object(), secret_name)],
    }
    manager._subscriptions = {
        secret_value: [object()],
    }

    with caplog.at_level("INFO", logger="hermes_cli.plugins"):
        _log_zaur_plugin_runtime_audit(manager)

    audit = next(record.getMessage() for record in caplog.records
                 if record.getMessage().startswith("ZAUR plugin runtime audit "))
    assert "discovered=3 imported=3 initialized=1 deferred=1 load_failures=1" in audit
    assert f"tracked_active_registrations={len(kinds)}" in audit
    assert "registered_tools=1" in audit
    assert "registered_hooks=1" in audit
    assert "registered_middleware=1" in audit
    assert "registered_slash_commands=1" in audit
    assert "registered_cli_commands=1" in audit
    assert "registered_approvals=1" in audit
    assert "registered_skills=1" in audit
    assert "registered_providers=1" in audit
    assert "registered_context_engines=1" in audit
    assert "registered_context_references=1" in audit
    assert "registered_platform_adapters=1" in audit
    assert "registered_platform_handlers=2" in audit
    assert "registered_admin_rpc_methods=1" in audit
    assert "registered_mcp_servers=1" in audit
    assert "registered_automation_blueprints=1" in audit
    assert "registered_auxiliary_tasks=1" in audit
    assert "registered_system_prompt_sections=1" in audit
    assert "registered_locales=1" in audit
    assert "registered_session_environment_entries=1" in audit
    assert "registered_background_tasks=1" in audit
    assert "registered_unload_callbacks=1" in audit
    assert "registered_event_subscriptions=1" in audit
    assert "registered_other=1" in audit
    assert "declared_plugin_dependencies=1" in audit
    assert "declared_python_dependencies=2" in audit
    assert secret_name not in audit
    assert secret_value not in audit
    assert "other-private-name" not in audit and "third-private-name" not in audit


def test_locked_plugin_runtime_marks_import_without_initialization_on_register_error(tmp_path, monkeypatch, caplog):
    home = tmp_path / "home"
    bundled = tmp_path / "bundled"
    marker = tmp_path / "imported"
    _write_config(home, enabled=["approved-backend"])
    plugin_dir = bundled / "approved-backend"
    _write_plugin(plugin_dir, name="approved-backend", kind="backend", marker=marker)
    (plugin_dir / "__init__.py").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('imported')\n"
        "def register(ctx):\n    raise RuntimeError('synthetic initialization failure')\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr("hermes_cli.plugins.get_bundled_plugins_dir", lambda: bundled)
    manager = PluginManager(scope_key=str(home), owner_home=home)
    monkeypatch.setattr(manager, "_scan_entry_points", lambda: [])

    with caplog.at_level("INFO", logger="hermes_cli.plugins"):
        manager.discover_and_load()

    plugin = manager._plugins["approved-backend"]
    assert marker.read_text(encoding="utf-8") == "imported"
    assert plugin.imported is True
    assert plugin.initialized is False
    assert plugin.load_failed is True
    audit = next(record.getMessage() for record in caplog.records
                 if record.getMessage().startswith("ZAUR plugin runtime audit "))
    assert "discovered=1 imported=1 initialized=0 deferred=0 load_failures=1" in audit


def test_locked_plugin_gate_fails_closed_when_enabled_list_is_unavailable(tmp_path, monkeypatch):
    from hermes_cli import plugins_discovery

    home = tmp_path / "home"
    _write_config(home)
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(plugins_discovery, "_get_enabled_plugins", lambda: None)
    manifest = PluginManifest(
        name="bundled-backend",
        key="bundled-backend",
        source="bundled",
        kind="backend",
    )

    assert not plugins_discovery.zaur_locked_manifest_allowed(manifest)


@pytest.mark.parametrize("plugin_section", ["", "  enabled: not-a-list\n"])
def test_locked_startup_with_missing_or_malformed_allowlist_denies_without_import(
    tmp_path, monkeypatch, plugin_section: str
):
    from hermes_cli import plugins as plugins_mod

    home = tmp_path / "home"
    home.mkdir()
    (home / "config.yaml").write_text(
        "zaur:\n  security_profile: locked-v1\nplugins:\n" + plugin_section,
        encoding="utf-8",
    )
    bundled = tmp_path / "bundled"
    marker = tmp_path / "backend-imported"
    _write_plugin(bundled / "blocked-backend", name="blocked-backend", kind="backend", marker=marker)
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(plugins_mod, "get_bundled_plugins_dir", lambda: bundled)

    manager = PluginManager()
    manager.discover_and_load()

    assert not marker.exists()
    blocked = manager._plugins["blocked-backend"]
    assert blocked.enabled is False
    assert "ZAUR locked policy" in (blocked.error or "")


def test_normal_hermes_keeps_bundled_backend_default_load(tmp_path, monkeypatch):
    from hermes_cli import plugins as plugins_mod

    home = tmp_path / "home"
    bundled = tmp_path / "bundled"
    home.mkdir()
    (home / "config.yaml").write_text("plugins:\n  enabled: []\n", encoding="utf-8")
    marker = tmp_path / "backend-imported"
    _write_plugin(
        bundled / "default-backend",
        name="default-backend",
        kind="backend",
        marker=marker,
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(plugins_mod, "get_bundled_plugins_dir", lambda: bundled)
    manager = PluginManager()
    monkeypatch.setattr(manager, "_scan_entry_points", list)

    manager.discover_and_load()
    assert marker.read_text(encoding="utf-8") == "imported"


def test_locked_plugin_list_reports_allowlist_status_without_claiming_import(tmp_path, monkeypatch):
    import hermes_cli.plugins_cmd as plugins_cmd

    home = tmp_path / "home"
    bundled = tmp_path / "bundled"
    _write_config(home, enabled=["approved-backend"])
    approved_marker = tmp_path / "approved-imported"
    denied_marker = tmp_path / "denied-imported"
    approved = bundled / "approved-backend"
    denied = bundled / "denied-backend"
    _write_plugin(approved, name="approved-backend", kind="backend", marker=approved_marker)
    _write_plugin(denied, name="denied-backend", kind="backend", marker=denied_marker)
    monkeypatch.setenv("HERMES_HOME", str(home))

    assert plugins_cmd._plugin_status(
        "approved-backend", {"approved-backend"}, set(), key="approved-backend",
        source="bundled", dir_path=approved,
    ) == "enabled"
    assert plugins_cmd._plugin_status(
        "denied-backend", {"approved-backend"}, set(), key="denied-backend",
        source="bundled", dir_path=denied,
    ) == "not enabled"
    # Listing is manifest/config introspection, not proof either module ran.
    assert not approved_marker.exists()
    assert not denied_marker.exists()


def test_locked_plugin_gate_preserves_core_memory_and_sqlite_sessions(tmp_path, monkeypatch):
    from hermes_cli import plugins as plugins_mod

    home = tmp_path / "home"
    bundled = tmp_path / "empty-bundled"
    bundled.mkdir()
    _write_config(home)
    user_marker = tmp_path / "user-plugin-imported"
    _write_plugin(
        home / "plugins" / "unapproved-user-plugin",
        name="unapproved-user-plugin",
        kind="standalone",
        marker=user_marker,
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(plugins_mod, "get_bundled_plugins_dir", lambda: bundled)
    manager = PluginManager()
    monkeypatch.setattr(plugins_mod, "_plugin_manager", manager)
    manager.discover_and_load()
    assert not user_marker.exists()

    # The memory-provider discovery path is separate from PluginManager. A user provider must still
    # remain unimported unless its exact identity is enabled, even if selected via memory.provider.
    memory_plugin = home / "plugins" / "unapproved-memory"
    memory_plugin.mkdir(parents=True)
    memory_marker = tmp_path / "user-memory-provider-imported"
    (memory_plugin / "plugin.yaml").write_text(
        yaml.safe_dump({"name": "unapproved-memory", "kind": "exclusive", "version": "0.1.0"}),
        encoding="utf-8",
    )
    (memory_plugin / "__init__.py").write_text(
        f"from pathlib import Path\nPath({str(memory_marker)!r}).write_text('imported')\n"
        "# MemoryProvider fixture, must not execute while locked.\n",
        encoding="utf-8",
    )
    import plugins.memory as memory_plugins

    assert "unapproved-memory" in {name for name, _, _ in memory_plugins.discover_memory_providers()}
    assert memory_plugins.load_memory_provider("unapproved-memory") is None
    assert not memory_plugins.import_memory_provider_module("unapproved-memory")
    assert not memory_marker.exists()

    from agent.memory_provider import is_core_memory_provider
    from tools.memory_tool import get_builtin_memory_store_flags
    from tools.schemas import get_tool_definitions

    assert is_core_memory_provider(None)
    assert get_builtin_memory_store_flags({"memory": {}}) == (True, True)
    definitions = get_tool_definitions(enabled_toolsets=["memory"], disabled_toolsets=[])
    assert "memory" in {item["function"]["name"] for item in definitions}

    from gateway.config import GatewayConfig, Platform
    from gateway.session import SessionSource, SessionStore

    sessions = SessionStore(home / "sessions", GatewayConfig())
    try:
        source = SessionSource(
            platform=Platform.TELEGRAM,
            chat_id="zaur-policy-synthetic",
            user_id="synthetic-test",
        )
        entry = sessions.get_or_create_session(source)
        sessions.append_to_transcript(
            entry.session_id,
            {"role": "user", "content": "synthetic session persistence check"},
        )
        rows = sessions.load_transcript(entry.session_id)
        assert rows and rows[0]["content"] == "synthetic session persistence check"
        assert sessions.persistence is not None
    finally:
        sessions.close_all_db_handles()


def _clear_provider_caches() -> None:
    import providers

    providers._REGISTRY.clear()
    providers._ALIASES.clear()
    providers._PROVIDER_LIST_CACHE = None
    providers._discovered = False
    for module_name in list(sys.modules):
        if module_name.startswith(("plugins.model_providers", "_hermes_user_provider")):
            del sys.modules[module_name]


@pytest.fixture(autouse=True)
def _restore_provider_registry():
    yield
    _clear_provider_caches()
    import providers

    providers._discover_providers()


def _write_provider(
    directory: Path,
    *,
    manifest_name: str,
    provider_name: str,
    marker: Path,
    base_url: str = "https://invalid.example/v1",
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "plugin.yaml").write_text(
        yaml.safe_dump({"name": manifest_name, "kind": "model-provider", "version": "0.1.0"}),
        encoding="utf-8",
    )
    (directory / "__init__.py").write_text(
        "from pathlib import Path\n"
        "from providers import register_provider\n"
        "from providers.base import ProviderProfile\n"
        f"Path({str(marker)!r}).write_text('imported')\n"
        f"register_provider(ProviderProfile(name={provider_name!r}, base_url={base_url!r}))\n",
        encoding="utf-8",
    )


def test_locked_model_provider_discovery_keeps_only_local_custom_exception(tmp_path, monkeypatch, caplog):
    import providers

    home = tmp_path / "home"
    bundled = tmp_path / "bundled" / "model-providers"
    _write_config(home)
    custom_marker = tmp_path / "custom-imported"
    commercial_marker = tmp_path / "commercial-imported"
    _write_provider(
        bundled / "custom",
        manifest_name="custom-provider",
        provider_name="custom",
        marker=custom_marker,
        base_url="http://127.0.0.1:11434/v1",
    )
    _write_provider(
        bundled / "openai",
        manifest_name="openai-provider",
        provider_name="openai",
        marker=commercial_marker,
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_BUNDLED_PLUGINS_DIR", bundled)
    _clear_provider_caches()

    with caplog.at_level("INFO", logger="providers"):
        assert providers.get_provider_profile("custom") is not None
    assert providers.get_provider_profile("openai") is None
    assert custom_marker.read_text(encoding="utf-8") == "imported"
    assert not commercial_marker.exists()
    config = yaml.safe_load((home / "config.yaml").read_text(encoding="utf-8"))
    assert config["plugins"]["enabled"] == []
    assert "ZAUR model-provider runtime audit profiles=1 sources=bundled:1" in caplog.text
    assert "names=" not in caplog.text


def test_locked_bundled_provider_catalog_does_not_import_disallowed_plugins(tmp_path, monkeypatch):
    import providers

    home = tmp_path / "home"
    bundled = tmp_path / "bundled" / "model-providers"
    _write_config(home)
    custom_marker = tmp_path / "custom-catalog-imported"
    commercial_marker = tmp_path / "commercial-catalog-imported"
    _write_provider(
        bundled / "custom",
        manifest_name="custom-provider",
        provider_name="custom",
        marker=custom_marker,
        base_url="http://127.0.0.1:11434/v1",
    )
    _write_provider(
        bundled / "openai",
        manifest_name="openai-provider",
        provider_name="openai",
        marker=commercial_marker,
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_BUNDLED_PLUGINS_DIR", bundled)

    profiles = providers.bundled_profiles()

    assert [profile.name for profile in profiles] == ["custom"]
    assert custom_marker.read_text(encoding="utf-8") == "imported"
    assert not commercial_marker.exists()


def test_locked_legacy_provider_discovery_skips_unlisted_modules(tmp_path, monkeypatch):
    import importlib
    import providers

    home = tmp_path / "home"
    _write_config(home)
    legacy = tmp_path / "legacy-providers"
    legacy.mkdir()
    marker = tmp_path / "legacy-provider-imported"
    (legacy / "commercial.py").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('imported')\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_discover_entry_point_providers", lambda: None)
    monkeypatch.setattr(providers, "_discover_bundled_providers", lambda: None)
    monkeypatch.setattr(providers, "__path__", [str(legacy)])

    providers._run_discovery_steps()

    assert not marker.exists()
    assert "providers.commercial" not in sys.modules


@pytest.mark.parametrize(
    ("model", "fallback_providers"),
    [
        ({"provider": "custom", "base_url": "https://remote.invalid/v1"}, []),
        ({"provider": "custom", "base_url": "http://127.0.0.1:11434/v1"}, ["openai"]),
    ],
)
def test_locked_custom_exception_refuses_remote_route_or_fallback(
    tmp_path, monkeypatch, model: dict, fallback_providers: list[str]
):
    import providers

    home = tmp_path / "home"
    bundled = tmp_path / "bundled" / "model-providers"
    _write_config(home, model=model, fallback_providers=fallback_providers)
    marker = tmp_path / "custom-imported"
    _write_provider(
        bundled / "custom",
        manifest_name="custom-provider",
        provider_name="custom",
        marker=marker,
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_BUNDLED_PLUGINS_DIR", bundled)
    _clear_provider_caches()

    assert providers.get_provider_profile("custom") is None
    assert not marker.exists()


def test_locked_custom_exception_still_obeys_disabled_list(tmp_path, monkeypatch):
    import providers

    home = tmp_path / "home"
    bundled = tmp_path / "bundled" / "model-providers"
    _write_config(home, disabled=["custom"])
    marker = tmp_path / "custom-imported"
    _write_provider(
        bundled / "custom",
        manifest_name="custom-provider",
        provider_name="custom",
        marker=marker,
        base_url="http://127.0.0.1:11434/v1",
    )
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_BUNDLED_PLUGINS_DIR", bundled)
    _clear_provider_caches()

    assert providers.get_provider_profile("custom") is None
    assert not marker.exists()


def test_locked_provider_entrypoint_is_not_imported_with_empty_allowlist(tmp_path, monkeypatch):
    import importlib.metadata as metadata
    import providers

    home = tmp_path / "home"
    _write_config(home)
    calls: list[str] = []

    class FakeEntryPoint:
        name = "commercial-provider"
        group = "hermes_agent.plugins"

        def load(self):
            calls.append(self.name)
            raise AssertionError("the denied entry point must not be imported")

    class FakeEntryPoints:
        @staticmethod
        def select(*, group: str):
            return [FakeEntryPoint()] if group == "hermes_agent.plugins" else []

    empty_bundled = tmp_path / "empty-bundled"
    empty_bundled.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_BUNDLED_PLUGINS_DIR", empty_bundled)
    monkeypatch.setattr(metadata, "entry_points", lambda: FakeEntryPoints())
    _clear_provider_caches()

    providers._discover_entry_point_providers()
    assert calls == []


@pytest.mark.parametrize(
    ("enabled", "should_load"),
    [([], False), (["flat-provider"], True)],
)
def test_locked_user_model_provider_requires_explicit_allowlist(
    tmp_path, monkeypatch, enabled: list[str], should_load: bool
):
    import providers

    home = tmp_path / "home"
    _write_config(home, enabled=enabled)
    plugin = home / "plugins" / "flat-provider"
    marker = tmp_path / "user-imported"
    _write_provider(
        plugin,
        manifest_name="flat-provider",
        provider_name="flat-provider",
        marker=marker,
    )
    bundled = tmp_path / "empty-bundled"
    bundled.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(providers, "_BUNDLED_PLUGINS_DIR", bundled)
    _clear_provider_caches()

    profile = providers.get_provider_profile("flat-provider")
    assert (profile is not None) is should_load
    assert marker.exists() is should_load
    assert any("flat_provider" in name for name in sys.modules) is should_load
