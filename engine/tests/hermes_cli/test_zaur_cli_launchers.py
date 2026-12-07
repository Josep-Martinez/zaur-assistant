"""Locked-mode CLI dispatch must not start Hermes host-facing surfaces."""

import sys
from types import SimpleNamespace

import pytest


def _identify_zaur(monkeypatch):
    monkeypatch.setenv("ZAUR_DEFAULT_CONFIG_FILE", "/synthetic/zaur-config.yaml")


@pytest.mark.parametrize("argv", [
    ["serve"], ["webapp"], ["dashboard"], ["desktop"], ["gui"], ["--tui"],
])
def test_dispatcher_refuses_locked_host_launchers_before_fast_paths(argv, monkeypatch):
    from hermes_cli import main

    _identify_zaur(monkeypatch)
    with pytest.raises(SystemExit) as exc:
        main._guard_locked_cli_launcher(argv)
    assert exc.value.code == 78


@pytest.mark.parametrize("argv", [["chat"], ["gateway", "run"]])
def test_dispatcher_keeps_chat_and_gateway_run_available(argv, monkeypatch):
    from hermes_cli import main

    _identify_zaur(monkeypatch)
    assert main._guard_locked_cli_launcher(argv) is None


@pytest.mark.parametrize("argv", [["dashboard", "--status"], ["dashboard", "--stop"]])
def test_dispatcher_keeps_dashboard_status_and_stop_available(argv, monkeypatch):
    from hermes_cli import main

    _identify_zaur(monkeypatch)
    assert main._guard_locked_cli_launcher(argv) is None


def test_serve_and_webapp_handlers_do_not_start_listeners_in_locked_mode(monkeypatch):
    from hermes_cli import main
    from hermes_cli import webapp_launcher

    _identify_zaur(monkeypatch)
    started = []
    monkeypatch.setattr(main, "_start_dashboard_server", lambda *a, **k: started.append("serve"))
    monkeypatch.setattr(webapp_launcher, "_ensure", lambda *a, **k: started.append("webapp"))

    with pytest.raises(SystemExit) as serve_exc:
        main.cmd_dashboard(SimpleNamespace())
    with pytest.raises(SystemExit) as webapp_exc:
        webapp_launcher.cmd_webapp(SimpleNamespace())

    assert serve_exc.value.code == webapp_exc.value.code == 78
    assert started == []


def test_desktop_handler_does_not_start_electron_in_locked_mode(monkeypatch):
    from hermes_cli import main_desktop

    _identify_zaur(monkeypatch)
    launched = []
    monkeypatch.setattr(main_desktop, "_launch_installed_macos_desktop_app", lambda: launched.append(True))

    with pytest.raises(SystemExit) as exc:
        main_desktop.cmd_gui(SimpleNamespace())

    assert exc.value.code == 78
    assert launched == []


def test_chat_tui_handler_does_not_launch_a_pty_in_locked_mode(monkeypatch):
    from hermes_cli import main
    from hermes_cli import stream_json

    _identify_zaur(monkeypatch)
    launched = []
    monkeypatch.setattr(stream_json, "stream_json_requested", lambda args: False)
    monkeypatch.setattr(main, "_bypass_chat_launch", lambda args: False)
    monkeypatch.setattr(main, "_apply_safe_mode", lambda args: None)
    monkeypatch.setattr(main, "_apply_user_config_bypass", lambda args: None)
    monkeypatch.setattr(main, "_guard_noninteractive_user_config", lambda args: None)
    monkeypatch.setattr(main, "_resolve_use_tui", lambda args: True)
    monkeypatch.setattr(main, "_launch_tui", lambda *a, **k: launched.append(True))

    with pytest.raises(SystemExit) as exc:
        main.cmd_chat(SimpleNamespace(tui=True, tui_native=False, cli=False))

    assert exc.value.code == 78
    assert launched == []


def test_main_blocks_before_any_launcher_and_leaves_gateway_chat_paths_open(monkeypatch):
    from hermes_cli import main

    _identify_zaur(monkeypatch)
    called = []
    monkeypatch.setattr(main, "_set_process_title", lambda: called.append("process-title"))
    monkeypatch.setattr(sys, "argv", ["hermes", "serve"])

    with pytest.raises(SystemExit) as exc:
        main.main()

    assert exc.value.code == 78
    assert called == []


@pytest.mark.parametrize("flag,env_name", [
    ("--yolo", "HERMES_YOLO_MODE"),
    ("--accept-hooks", "HERMES_ACCEPT_HOOKS"),
])
def test_locked_launcher_rejects_bypass_flags_and_scrubs_inherited_state(monkeypatch, flag, env_name):
    from hermes_cli import main

    _identify_zaur(monkeypatch)
    monkeypatch.setenv(env_name, "1")
    with pytest.raises(SystemExit) as exc:
        main._guard_locked_cli_launcher([flag])
    assert exc.value.code == 78
    assert env_name not in __import__("os").environ


def test_locked_launcher_scrubs_inherited_bypass_without_enabling_it(monkeypatch):
    import os
    from hermes_cli import main

    _identify_zaur(monkeypatch)
    monkeypatch.setenv("HERMES_YOLO_MODE", "1")
    monkeypatch.setenv("HERMES_ACCEPT_HOOKS", "true")
    assert main._guard_locked_cli_launcher(["chat"]) is None
    assert "HERMES_YOLO_MODE" not in os.environ
    assert "HERMES_ACCEPT_HOOKS" not in os.environ


def test_stream_json_chat_still_refuses_explicit_yolo(monkeypatch):
    from hermes_cli import main, stream_json

    _identify_zaur(monkeypatch)
    monkeypatch.setattr(stream_json, "stream_json_requested", lambda _args: True)
    monkeypatch.setattr(main, "_bypass_chat_launch", lambda _args: False)
    monkeypatch.setattr("hermes_cli.gateway_chat_startup.launch_gateway_chat",
                        lambda _args: pytest.fail("stream-json launched with yolo"))
    with pytest.raises(SystemExit) as exc:
        main.cmd_chat(SimpleNamespace(yolo=True, accept_hooks=False, safe_mode=False,
                                     ignore_user_config=False))
    assert exc.value.code == 78

