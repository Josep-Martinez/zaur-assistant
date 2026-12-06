"""The locked ZAUR profile cannot inherit approval bypasses from Hermes state."""

import pytest


def test_locked_profile_forces_manual_approval_even_after_migration(monkeypatch):
    from approval import context, gate

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")
    monkeypatch.setattr(context, "_get_approval_config", lambda: {"mode": "off"})
    monkeypatch.setattr(gate, "_YOLO_MODE_FROZEN", True)
    monkeypatch.setattr(gate, "is_session_yolo_enabled", lambda _session: True)

    assert context._get_approval_mode() == "manual"
    assert gate._yolo_active() is False
    assert gate.is_approval_bypass_active_for_session("synthetic-session") is False


def test_unattended_stream_json_does_not_turn_into_yolo_under_lock(monkeypatch):
    from approval import gate

    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur.yaml")
    monkeypatch.setattr(gate, "_YOLO_MODE_FROZEN", False)
    monkeypatch.setattr(gate, "is_current_session_yolo_enabled", lambda: False)
    assert gate._yolo_active() is False
