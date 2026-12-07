"""Locked-v1 never starts MCP or autonomous cron work before a local session exists."""

from __future__ import annotations

from types import SimpleNamespace

import pytest


def _activate_locked_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", str(tmp_path / "zaur.yaml"))


@pytest.mark.asyncio
async def test_gateway_mcp_startup_returns_before_importing_discovery(monkeypatch, tmp_path):
    from gateway import run

    _activate_locked_profile(monkeypatch, tmp_path)
    monkeypatch.setattr(
        "tools.mcp.discovery.discover_mcp_tools",
        lambda: pytest.fail("locked gateway startup must not discover or spawn MCP servers"),
    )

    await run._discover_gateway_mcp_tools(SimpleNamespace(multiplex_profiles=True))


def test_locked_mcp_discovery_registration_and_reconcile_are_noops(monkeypatch, tmp_path):
    from tools.mcp import discovery

    _activate_locked_profile(monkeypatch, tmp_path)
    monkeypatch.setattr(discovery._config, "_load_mcp_config",
                        lambda: pytest.fail("locked MCP path must not read server config"))
    monkeypatch.setattr("tools.mcp.client._ensure_mcp_sdk",
                        lambda: pytest.fail("locked MCP path must not initialize the SDK"))

    assert discovery.register_mcp_servers({"synthetic": {"command": "never-run"}}) == []
    assert discovery.discover_mcp_tools() == []
    assert discovery.reconcile_mcp_servers_with_config() == {
        "removed": [], "added": [], "pending": [],
    }


@pytest.mark.asyncio
async def test_locked_gateway_boot_skips_scheduler_resolution_and_ticker(monkeypatch, tmp_path):
    from gateway import run_bootstrap
    from gateway.runtime_ownership import process_ownership
    from gateway.config import GatewayConfig

    _activate_locked_profile(monkeypatch, tmp_path)
    writers = []
    monkeypatch.setattr(process_ownership, "start_writer", writers.append)
    monkeypatch.setattr(
        "cron.scheduler_provider.resolve_cron_scheduler",
        lambda: pytest.fail("locked gateway must not resolve a cron provider"),
    )
    runner = SimpleNamespace(
        config=GatewayConfig(), adapters={}, _primary_profile_name="default",
        _draining=False, _external_drain_active=False,
    )

    cron_stop, provider, ticker, housekeeping = run_bootstrap._start_gateway_start_cron_and_housekeeping(runner)

    assert cron_stop.is_set() is False
    assert provider is None and runner._cron_provider is None
    assert ticker is None
    assert writers == [housekeeping]
    assert housekeeping.name == "gateway-housekeeping"


def test_locked_control_socket_cron_fire_is_refused_before_scheduler_access(monkeypatch, tmp_path):
    from gateway.cron_fire import cron_fire_verb

    _activate_locked_profile(monkeypatch, tmp_path)
    handler = cron_fire_verb(runner=None, loop=None)

    assert handler({"job_id": "synthetic", "token": "synthetic"}) == {
        "status": 403,
        "body": {"error": "cron is disabled by the ZAUR locked security profile"},
    }


def test_locked_housekeeping_does_not_dispatch_queued_cron_workers(monkeypatch, tmp_path):
    import threading

    from gateway import run
    from gateway import run_delivery_queue_watch

    _activate_locked_profile(monkeypatch, tmp_path)
    labels = []
    monkeypatch.setattr(run, "_housekeeping_chore", lambda label, _fn: labels.append(label))
    monkeypatch.setattr(
        run_delivery_queue_watch, "DeliveryQueueWatch",
        lambda *args, **kwargs: pytest.fail("locked housekeeping must not watch cron delivery queues"),
    )
    monkeypatch.setattr(run_delivery_queue_watch, "wait_for_next_tick", lambda stop, *_a, **_kw: stop.set())
    stop = threading.Event()

    run._start_gateway_housekeeping(stop, adapters={}, loop=None, runner=object())

    assert "Restart-safe cron workers" not in labels
    assert "Misfire catch-up sweep" not in labels
    assert "Cron ticker supervisor" not in labels

