"""Locked local chat sessions have a pinned loopback model and no agent tools."""

from dataclasses import asdict, replace
from types import SimpleNamespace

import pytest


def _locked_config(base_url="http://127.0.0.1:11434/v1"):
    return {
        "zaur": {"security_profile": "locked-v1"},
        "model": {"provider": "custom", "default": "qwen3.5:4b", "base_url": base_url},
        "fallback_providers": [],
        "plugins": {"enabled": []},
        "mcp_servers": {},
        "agent": {"disabled_toolsets": []},
        "platform_toolsets": {"cli": ["terminal"]},
    }


def test_locked_policy_clears_profile_toolsets_and_suppresses_context(monkeypatch):
    from gateway.session_policy import build_policy

    policy = build_policy({"request_id": "synthetic", "source": "oneshot"}, _locked_config())

    assert policy.toolsets == ()
    assert policy.ignore_rules is True
    assert policy.security_profile == "locked-v1"
    assert policy.client_env_json is None
    assert policy.skills_prompt is None
    assert policy.config()["platform_toolsets"]["cli"] == []


@pytest.mark.parametrize("base_url", [
    "https://example.invalid/v1",
    "http://localhost:11434/v1",
    "http://127.0.0.1:9000/v1",
])
def test_locked_policy_refuses_non_ollama_routes(base_url):
    from gateway.session_policy import build_policy
    from persistence.core.errors import AuthorityRefusal

    with pytest.raises(AuthorityRefusal, match="invalid_params"):
        build_policy({"request_id": "synthetic", "source": "oneshot"}, _locked_config(base_url))


def test_authority_only_admits_turns_for_a_locked_session_receipt(monkeypatch):
    from gateway import session_controls
    from gateway.session_policy import build_policy
    from persistence.core.errors import AuthorityRefusal

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")
    authority = SimpleNamespace()
    connection = object.__new__(session_controls.AuthorityConnection)
    connection.authority = authority
    policy = build_policy({"request_id": "synthetic", "source": "oneshot"}, _locked_config())
    record = {"policy": asdict(policy)}

    class Bindings:
        def receipt(self, _session_id):
            return SimpleNamespace(policy=record["policy"])

    monkeypatch.setattr(session_controls, "authority_persistence",
                        lambda _authority: SimpleNamespace(bindings=Bindings()))
    ref = SimpleNamespace(session_id="synthetic-session")

    connection._require_locked_chat_session(ref)
    record["policy"] = asdict(replace(policy, security_profile=None))
    with pytest.raises(AuthorityRefusal, match="permission_denied"):
        connection._require_locked_chat_session(ref)


def test_locked_rpc_resume_requires_explicit_id_and_only_read_options():
    from hermes_cli.zaur_policy import is_rpc_method_allowed

    locked = {"zaur": {"security_profile": "locked-v1"}}
    assert is_rpc_method_allowed("session.resume", {"session_id": "local-session"}, locked)
    assert is_rpc_method_allowed("session.resume", {
        "session_id": "local-session", "omit_messages": True, "display_projection": False,
    }, locked)

    for params in (
        {},
        {"latest": "cli"},
        {"title": "legacy"},
        {"session_id": "local-session", "api_key": "synthetic"},
        {"session_id": "local-session", "editor": {}},
        {"session_id": "local-session", "source": "acp"},
        {"session_id": "local-session", "omit_messages": 1},
        {"session_id": "local-session", "display_projection": "true"},
        {"session_id": "  "},
    ):
        assert not is_rpc_method_allowed("session.resume", params, locked), params


@pytest.mark.asyncio
@pytest.mark.parametrize("receipt_exists", [False, True])
async def test_dispatch_refuses_legacy_session_before_adoption_or_handler(monkeypatch, receipt_exists):
    from gateway import session_controls
    from gateway.session_policy import build_policy
    from persistence.core.errors import AuthorityRefusal

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")
    adopted = []
    monkeypatch.setattr("gateway.session_presence.touch", lambda *args, **kwargs: None)
    monkeypatch.setattr("gateway.session_local_adoption.adopt_before_restore",
                        lambda *args, **kwargs: adopted.append(True))
    legacy_receipt = None
    if receipt_exists:
        policy = build_policy({"request_id": "synthetic", "source": "oneshot"}, _locked_config())
        legacy_receipt = SimpleNamespace(policy=asdict(replace(policy, security_profile=None)))

    class Bindings:
        def receipt(self, _session_id):
            if legacy_receipt is not None:
                return legacy_receipt
            raise AuthorityRefusal("not_found")

    authority = SimpleNamespace(
        profile_id="locked-profile", sessions={}, retiring=False,
    )
    monkeypatch.setattr(session_controls, "authority_persistence",
                        lambda _authority: SimpleNamespace(bindings=Bindings(),
                                                           sessions=SimpleNamespace(get=lambda _sid: None)))
    connection = object.__new__(session_controls.AuthorityConnection)
    connection.actor = SimpleNamespace(profile_id="locked-profile")
    connection.authority = authority
    connection._operator = False
    connection.handlers = lambda: pytest.fail("legacy session must be refused before handler lookup")

    response = await connection.dispatch({
        "jsonrpc": "2.0", "id": "resume-legacy", "method": "session.resume",
        "params": {"session_id": "legacy-session"},
    })

    assert response["error"]["data"]["reason"] == "permission_denied"
    assert adopted == []


@pytest.mark.asyncio
@pytest.mark.parametrize("method", [None, [], {}])
async def test_dispatch_rejects_non_string_json_rpc_method_before_policy_or_handlers(monkeypatch, method):
    from gateway import session_controls

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")
    monkeypatch.setattr("gateway.session_presence.touch",
                        lambda *args, **kwargs: pytest.fail("malformed method reached presence tracking"))
    connection = object.__new__(session_controls.AuthorityConnection)
    connection.handlers = lambda: pytest.fail("malformed method reached handler lookup")

    response = await connection.dispatch({
        "jsonrpc": "2.0", "id": "bad-method", "method": method, "params": {},
    })

    assert response == {
        "jsonrpc": "2.0", "id": "bad-method",
        "error": {"code": -32600, "message": "Invalid Request"},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("frame", [None, []])
async def test_dispatch_rejects_non_object_frame(frame):
    from gateway.session_controls import AuthorityConnection

    connection = object.__new__(AuthorityConnection)
    response = await connection.dispatch(frame)

    assert response == {
        "jsonrpc": "2.0", "id": frame.get("id") if isinstance(frame, dict) else None,
        "error": {"code": -32600, "message": "Invalid Request"},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("params", [None, [], "", False, 0])
async def test_dispatch_rejects_falsy_non_object_params_instead_of_defaulting_them(monkeypatch, params):
    from gateway import session_controls

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")
    connection = object.__new__(session_controls.AuthorityConnection)
    connection.handlers = lambda: pytest.fail("invalid params reached handler lookup")

    response = await connection.dispatch({
        "jsonrpc": "2.0", "id": "bad-params", "method": "session.create", "params": params,
    })

    assert response["error"]["message"] == "invalid_params"
    assert response["error"]["data"]["reason"] == "invalid_params"


@pytest.mark.asyncio
async def test_resume_checks_receipt_before_consuming_replay_state(monkeypatch):
    from gateway import session_controls
    from gateway.session_contract import SessionRef
    from persistence.core.errors import AuthorityRefusal

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")

    class Bindings:
        def receipt(self, _session_id):
            raise AuthorityRefusal("not_found")

    monkeypatch.setattr(session_controls, "authority_persistence",
                        lambda _authority: SimpleNamespace(bindings=Bindings(),
                                                           sessions=SimpleNamespace(get=lambda _sid: None)))
    connection = object.__new__(session_controls.AuthorityConnection)
    connection.authority = SimpleNamespace()
    connection.replay_cursors = {"legacy-session": "cursor"}
    connection.reconnects = {"legacy-session"}

    with pytest.raises(AuthorityRefusal, match="permission_denied"):
        await connection.resume(SessionRef("locked-profile", "legacy-session"), {})

    assert connection.replay_cursors["legacy-session"] == "cursor"
    assert "legacy-session" in connection.reconnects
