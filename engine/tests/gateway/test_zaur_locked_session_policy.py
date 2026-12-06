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
