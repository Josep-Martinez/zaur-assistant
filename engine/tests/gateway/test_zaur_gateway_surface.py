"""Locked ZAUR gateway keeps ticketed chat while refusing Hermes dashboard/host APIs."""

import asyncio
import sys
from types import SimpleNamespace

import pytest

from gateway import run_api


def _identify_zaur(monkeypatch):
    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur-config.yaml")


@pytest.mark.parametrize("path", ["/api/pty", "/api/config", "/api/cron/jobs", "/api/tools"])
def test_locked_dashboard_mount_denies_http_before_importing_web_server(path, monkeypatch):
    _identify_zaur(monkeypatch)
    mount = run_api.GatewayDashboardMount(SimpleNamespace(), SimpleNamespace(bound_host="127.0.0.1"))
    ensure_calls = []

    async def ensure_must_not_run():
        ensure_calls.append(True)
        raise AssertionError("locked gateway imported the dashboard API")

    monkeypatch.setattr(mount, "ensure", ensure_must_not_run)
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": "GET", "path": path, "headers": [],
             "query_string": b"", "client": ("127.0.0.1", 1234), "server": ("127.0.0.1", 9000),
             "asgi": {"version": "3.0"}}
    asyncio.run(mount(scope, receive, send))

    assert sent[0]["status"] == 404
    assert ensure_calls == []
    assert not mount.loaded


def test_locked_dashboard_mount_denies_websocket_before_importing_web_server(monkeypatch):
    _identify_zaur(monkeypatch)
    mount = run_api.GatewayDashboardMount(SimpleNamespace(), SimpleNamespace(bound_host="127.0.0.1"))
    ensure_calls = []

    async def ensure_must_not_run():
        ensure_calls.append(True)
        raise AssertionError("locked gateway imported the dashboard API")

    monkeypatch.setattr(mount, "ensure", ensure_must_not_run)
    sent = []

    async def send(message):
        sent.append(message)

    scope = {"type": "websocket", "path": "/api/pty/ws", "headers": [], "query_string": b"",
             "client": ("127.0.0.1", 1234), "server": ("127.0.0.1", 9000)}
    asyncio.run(mount(scope, None, send))

    assert sent == [{"type": "websocket.close", "code": 4403}]
    assert ensure_calls == []
    assert not mount.loaded


def test_locked_gateway_skips_dashboard_warmup(monkeypatch):
    _identify_zaur(monkeypatch)
    mount = run_api.GatewayDashboardMount(SimpleNamespace(), SimpleNamespace(bound_host="127.0.0.1"))
    runner = SimpleNamespace(session_api=SimpleNamespace(app=mount))
    run_api.warm_gateway_dashboard(runner)
    assert not hasattr(runner, "_gateway_dashboard_warmup")
    assert not mount.loaded


def test_locked_gateway_preserves_native_ticketed_api_ws(monkeypatch, tmp_path):
    _identify_zaur(monkeypatch)
    from gateway.runtime_bootstrap import TicketStore

    profile_id = str(tmp_path)
    tickets = TicketStore("owner", [profile_id])
    ticket = tickets.mint(profile_id=profile_id, subject="synthetic-user", purpose="interactive")
    authority = SimpleNamespace(
        persistence=SimpleNamespace(scope=SimpleNamespace(profile_dir=tmp_path.resolve())),
        profile_id=profile_id,
        runner=None,
    )
    runner = SimpleNamespace(
        _draining=False,
        session_runtime_descriptor={"state": "ready"},
        session_authority=authority,
        session_ticket_store=tickets,
    )
    mount = run_api.GatewayDashboardMount(runner, SimpleNamespace(
        bound_host="127.0.0.1", bound_port=9000, auth_required=False,
        trusted_public_hosts=frozenset(), loopback_companion=None,
    ))
    api = run_api.GatewayRuntimeAPI(mount, runner, mount)
    handled = []
    sent = []

    async def load_native_handler():
        async def handler(ws, **kwargs):
            handled.append(kwargs["auth_identity"]["user_id"])
            await ws.close()
        return handler

    monkeypatch.setattr(run_api, "session_socket_handler", load_native_handler)
    # Do not import the Hermes webapp; this flag is consulted only for its embedded-chat policy.
    monkeypatch.setitem(sys.modules, "hermes_cli.web_server", SimpleNamespace(
        _DASHBOARD_EMBEDDED_CHAT_ENABLED=True))

    async def receive():
        return {"type": "websocket.connect"}

    async def send(message):
        sent.append(message)

    protocols = f"hermes-gateway-v1, hermes-gateway-ticket.{ticket}"
    scope = {
        "type": "websocket", "path": "/api/ws", "scheme": "ws", "query_string": b"",
        "client": ("127.0.0.1", 1234), "server": ("127.0.0.1", 9000),
        "headers": [(b"host", b"127.0.0.1:9000"),
                    (b"sec-websocket-protocol", protocols.encode())],
        "subprotocols": protocols.split(", "),
    }
    asyncio.run(api(scope, receive, send))

    assert handled == ["synthetic-user"]
    assert not mount.loaded  # native chat does not mount Hermes' dashboard app


@pytest.mark.asyncio
async def test_locked_rpc_dispatch_drops_server_request_responses_before_resolution(monkeypatch):
    _identify_zaur(monkeypatch)
    from tui_gateway import server, server_requests

    resolved = []
    monkeypatch.setattr(server_requests, "resolve_response", lambda *a, **k: resolved.append(True))
    result = server.dispatch({"jsonrpc": "2.0", "id": "srq-sensitive", "result": {"value": "yes"}})
    assert result is None
    assert resolved == []


def test_locked_rpc_dispatch_refuses_blocked_command_discovery_handlers(monkeypatch):
    _identify_zaur(monkeypatch)
    from tui_gateway import server

    catalog = server.handle_request({"id": "catalog", "method": "commands.catalog", "params": {}})
    completions = server.handle_request({
        "id": "complete", "method": "complete.slash", "params": {"text": "/"},
    })
    assert catalog["error"]["code"] == 4018
    assert completions["error"]["code"] == 4018


def test_locked_authority_dispatch_drops_server_request_responses_before_resolution(monkeypatch):
    _identify_zaur(monkeypatch)
    from gateway.session_controls import AuthorityConnection

    connection = object.__new__(AuthorityConnection)
    resolved = []
    monkeypatch.setattr(connection, "_resolve_response", lambda frame: resolved.append(frame), raising=False)
    result = asyncio.run(connection.dispatch({
        "jsonrpc": "2.0", "id": "srq-sensitive", "result": {"value": "yes"},
    }))
    assert result is None
    assert resolved == []
