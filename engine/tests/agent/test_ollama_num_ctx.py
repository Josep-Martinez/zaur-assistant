"""Tests for Ollama num_ctx context length detection and injection.

Covers:
  agent/model_metadata.py — query_ollama_num_ctx()
  run_agent.py — _ollama_num_ctx detection + extra_body injection
"""

from unittest.mock import patch, MagicMock

import pytest


from agent.model_metadata import query_ollama_num_ctx, query_ollama_supports_vision
from agent.conversation_loop import _ollama_context_limit_error


# ═══════════════════════════════════════════════════════════════════════
# Level 1: query_ollama_num_ctx — Ollama API interaction
# ═══════════════════════════════════════════════════════════════════════


def _mock_httpx_client(show_response_data, status_code=200):
    """Create a mock httpx.Client context manager that returns given /api/show data."""
    mock_resp = MagicMock(status_code=status_code)
    mock_resp.json.return_value = show_response_data
    mock_client = MagicMock()
    mock_client.post.return_value = mock_resp
    mock_ctx = MagicMock()
    mock_ctx.__enter__ = MagicMock(return_value=mock_client)
    mock_ctx.__exit__ = MagicMock(return_value=False)
    return mock_ctx, mock_client


class TestQueryOllamaNumCtx:
    """Test the Ollama /api/show context length query."""

    def test_returns_context_from_model_info(self):
        """Should extract context_length from GGUF model_info metadata."""
        show_data = {
            "model_info": {"llama.context_length": 131072},
            "parameters": "",
        }
        mock_ctx, _ = _mock_httpx_client(show_data)

        with patch(
            "agent.model_metadata.detect_local_server_type", return_value="ollama"
        ):
            # httpx is imported inside the function — patch the module import
            import httpx

            with patch.object(httpx, "Client", return_value=mock_ctx):
                result = query_ollama_num_ctx(
                    "llama3.1:8b", "http://localhost:11434/v1"
                )

        assert result == 131072

    def test_prefers_explicit_num_ctx_from_modelfile(self):
        """If the Modelfile sets num_ctx explicitly, that should take priority."""
        show_data = {
            "model_info": {"llama.context_length": 131072},
            "parameters": "num_ctx 32768\ntemperature 0.7",
        }
        mock_ctx, _ = _mock_httpx_client(show_data)

        with patch(
            "agent.model_metadata.detect_local_server_type", return_value="ollama"
        ):
            import httpx

            with patch.object(httpx, "Client", return_value=mock_ctx):
                result = query_ollama_num_ctx("custom-model", "http://localhost:11434")

        assert result == 32768

    def test_strips_provider_prefix(self):
        """Should strip 'local:' prefix from model name before querying."""
        show_data = {
            "model_info": {"qwen2.context_length": 32768},
            "parameters": "",
        }
        mock_ctx, mock_client = _mock_httpx_client(show_data)

        with (
            patch(
                "agent.model_metadata.detect_local_server_type",
                return_value="ollama",
            ),
            # Keep this contract test independent of a prior successful probe cached on disk.
            patch("agent.model_metadata._local_probe_disk_get", return_value=None),
        ):
            import httpx

            with patch.object(httpx, "Client", return_value=mock_ctx):
                result = query_ollama_num_ctx(
                    "local:qwen2.5:7b", "http://localhost:11434/v1"
                )

        # Verify the post was called with stripped name (no "local:" prefix)
        call_args = mock_client.post.call_args
        assert call_args.kwargs["json"]["name"] == "qwen2.5:7b"
        assert result == 32768


class TestZaurSmallContextPreflight:
    def test_exact_locked_profile_can_use_context_with_output_reserve(self):
        agent = MagicMock(
            tools=[{"type": "function"}],
            _ollama_num_ctx=4096,
            _zaur_locked_small_context_allowed=True,
            max_tokens=768,
        )

        assert _ollama_context_limit_error(agent, 2788) is None

    def test_small_context_marker_requires_budget_and_output_headroom(self):
        for request_tokens, max_tokens in ((3201, 768), (2788, None), (2788, 0)):
            agent = MagicMock(
                tools=[{"type": "function"}],
                _ollama_num_ctx=4096,
                _zaur_locked_small_context_allowed=True,
                max_tokens=max_tokens,
            )

            assert _ollama_context_limit_error(agent, request_tokens)

    def test_unmarked_tool_agent_keeps_hermes_context_floor(self):
        agent = MagicMock(
            tools=[{"type": "function"}],
            _ollama_num_ctx=4096,
            _zaur_locked_small_context_allowed=False,
            max_tokens=768,
        )

        assert _ollama_context_limit_error(agent, 2788)


class TestQueryOllamaSupportsVision:
    """Test Ollama /api/show vision capability detection."""

    def test_returns_true_when_capabilities_include_vision(self):
        show_data = {"capabilities": ["completion", "vision"]}
        mock_ctx, _ = _mock_httpx_client(show_data)

        with patch(
            "agent.model_metadata.detect_local_server_type", return_value="ollama"
        ):
            import httpx

            with patch.object(httpx, "Client", return_value=mock_ctx):
                result = query_ollama_supports_vision(
                    "gemma4:e2b", "http://localhost:11434/v1"
                )

        assert result is True

    def test_falls_back_to_model_info_vision_block_count(self):
        show_data = {"model_info": {"gemma3.vision.block_count": 27}}
        mock_ctx, _ = _mock_httpx_client(show_data)

        with patch(
            "agent.model_metadata.detect_local_server_type", return_value="ollama"
        ):
            import httpx

            with patch.object(httpx, "Client", return_value=mock_ctx):
                result = query_ollama_supports_vision("llava", "http://localhost:11434")

        assert result is True

    def test_returns_none_for_non_ollama_server(self):
        with patch(
            "agent.model_metadata.detect_local_server_type", return_value="vllm"
        ):
            result = query_ollama_supports_vision("llava", "http://localhost:8000/v1")
        assert result is None


# ═══════════════════════════════════════════════════════════════════════
# Level 3: init-order — compressor window must clamp to effective num_ctx
# (#57275 residual claim 3 / #60103 init-order half)
# ═══════════════════════════════════════════════════════════════════════


def _build_agent(
    cfg,
    probed_ctx,
    base_url="http://127.0.0.1:11434/v1",
    enabled_toolsets=None,
):
    import agent.context_compressor as cc_mod

    with (
        patch("tools.schemas.get_tool_definitions", return_value=[]),
        patch("tools.schemas.check_toolset_requirements", return_value={}),
        patch("agent.process_bootstrap.OpenAI"),
        patch("hermes_cli.config.load_config", return_value=cfg),
        patch("hermes_cli.config.load_config_readonly", return_value=cfg),
        patch(
            "agent.model_metadata.get_model_context_length",
            return_value=probed_ctx,
        ),
        patch.object(
            cc_mod,
            "get_model_context_length",
            return_value=probed_ctx,
        ),
    ):
        from run_agent import AIAgent

        return AIAgent(
            model="gemma3:27b",
            api_key="ollama",
            provider=(
                cfg.get("model", {}).get("provider") if isinstance(cfg, dict) else None
            ),
            base_url=base_url,
            quiet_mode=True,
            skip_context_files=True,
            skip_memory=True,
            enabled_toolsets=enabled_toolsets,
        )


def _locked_config(context_length, base_url="http://127.0.0.1:11434/v1", toolsets=None):
    return {
        "zaur": {"security_profile": "locked-v1", "max_output_tokens": 768},
        "agent": {},
        "platform_toolsets": {"cli": [] if toolsets is None else toolsets},
        "model": {
            "provider": "custom",
            "default": "gemma3:27b",
            "base_url": base_url,
            "context_length": context_length,
            "ollama_num_ctx": context_length,
        },
        "fallback_providers": [],
        "plugins": {"enabled": []},
        "mcp_servers": {},
    }


class TestCompressorClampsToNumCtx:
    """A config setting ONLY model.ollama_num_ctx (no model.context_length)
    must not leave the compressor targeting the probed model window while
    requests run at the smaller served num_ctx."""

    def test_num_ctx_only_config_clamps_compressor_window(self):
        agent = _build_agent(
            {"agent": {}, "model": {"ollama_num_ctx": 65536}}, probed_ctx=262144
        )
        assert agent._ollama_num_ctx == 65536
        # The compressor must target the served window, not the probed 256K —
        # otherwise its trigger sits far above what the server accepts and
        # compaction never fires (#57275 claim 3).
        assert agent.context_compressor.context_length == 65536
        assert agent.context_compressor.threshold_tokens < 65536

    def test_larger_num_ctx_does_not_inflate_compressor_window(self):
        agent = _build_agent(
            {"agent": {}, "model": {"ollama_num_ctx": 131072}}, probed_ctx=65536
        )
        # num_ctx above the resolved window must not RAISE the compressor
        # window: the clamp is one-directional.
        assert agent.context_compressor.context_length == 65536


class TestServedNumCtxSatisfiesTheFloor:
    """#100437: the 64K floor judges the window a local Ollama server actually serves. A Modelfile
    or model.ollama_num_ctx at 64K+ is usable even when the GGUF metadata advertises 40K, so
    construction must succeed; the compressor still targets the smaller probed window."""

    def test_explicit_num_ctx_above_the_floor_admits_a_small_metadata_window(self):
        agent = _build_agent(
            {"agent": {}, "model": {"ollama_num_ctx": 65536}}, probed_ctx=40960
        )
        assert agent._ollama_num_ctx == 65536
        assert (
            agent.context_compressor.context_length == 40960
        )  # one-directional clamp unchanged

    def test_served_window_counts_only_for_a_local_endpoint(self):
        """Only a local server honours num_ctx; a stale override must not admit a hosted 40K model."""
        with pytest.raises(ValueError, match="below the minimum"):
            _build_agent(
                {"agent": {}, "model": {"ollama_num_ctx": 65536}},
                probed_ctx=40960,
                base_url="https://openrouter.ai/api/v1",
            )


class TestZaurLockedNoToolContext:
    """ZAUR's no-tools locked profile should not inherit Hermes' tool-heavy 64K floor."""

    def test_locked_local_profile_without_tools_accepts_configured_4k_window(self):
        with patch.dict("os.environ", {"ZAUR_INFERENCE_PROFILE": ""}):
            agent = _build_agent(_locked_config(4096), probed_ctx=4096)
        assert agent.tools == []
        assert agent._ollama_num_ctx == 4096
        assert agent.context_compressor.context_length == 4096

    def test_locked_profile_does_not_lower_floor_when_a_tool_is_present(self):
        with (
            patch(
                "tools.toolsets.agent_tool_surface",
                return_value=[
                    {
                        "type": "function",
                        "function": {
                            "name": "synthetic_add",
                            "parameters": {"type": "object"},
                        },
                    }
                ],
            ),
            pytest.raises(ValueError, match="below the minimum"),
        ):
            with patch.dict("os.environ", {"ZAUR_INFERENCE_PROFILE": ""}):
                _build_agent(
                    _locked_config(4096, toolsets=["test-tools"]), probed_ctx=4096
                )

    def test_locked_profile_still_requires_local_endpoint(self):
        remote = "https://inference.example.invalid/v1"
        with (
            patch.dict("os.environ", {"ZAUR_INFERENCE_PROFILE": ""}),
            pytest.raises(ValueError, match="below the minimum"),
        ):
            _build_agent(_locked_config(4096, remote), probed_ctx=4096, base_url=remote)

    @pytest.mark.parametrize(
        "endpoint",
        [
            "http://192.168.1.20:11434/v1",
            "http://ollama.local:11434/v1",
            "http://ollama:11434/v1",
            "http://100.64.0.10:11434/v1",
            "http://127.0.0.1:11435/v1",
        ],
    )
    def test_locked_profile_rejects_noncanonical_local_endpoints(self, endpoint):
        with (
            patch.dict("os.environ", {"ZAUR_INFERENCE_PROFILE": ""}),
            pytest.raises(ValueError, match="below the minimum"),
        ):
            _build_agent(
                _locked_config(4096, endpoint), probed_ctx=4096, base_url=endpoint
            )

    def test_locked_no_tool_profile_rejects_context_below_4k(self):
        with (
            patch.dict("os.environ", {"ZAUR_INFERENCE_PROFILE": ""}),
            pytest.raises(ValueError, match="below the minimum"),
        ):
            _build_agent(_locked_config(2048), probed_ctx=2048)

    def test_context_engine_tool_injected_after_initialization_still_requires_64k(self):
        def inject_tool(agent):
            agent.tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": "lcm_search",
                        "parameters": {"type": "object"},
                    },
                }
            )

        with (
            patch.dict("os.environ", {"ZAUR_INFERENCE_PROFILE": ""}),
            patch(
                "agent.agent_init._inject_context_engine_tools", side_effect=inject_tool
            ),
            pytest.raises(ValueError, match="below the minimum"),
        ):
            _build_agent(_locked_config(4096), probed_ctx=4096)


def _calculator_tool_schema():
    return {
        "type": "function",
        "function": {
            "name": "zaur_test_add",
            "description": "Add two bounded integers (ZAUR test profile only).",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {
                        "type": "integer",
                        "minimum": -1_000_000_000,
                        "maximum": 1_000_000_000,
                    },
                    "b": {
                        "type": "integer",
                        "minimum": -1_000_000_000,
                        "maximum": 1_000_000_000,
                    },
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        },
    }


class TestZaurLockedCalculatorContext:
    """Only exact operator-only test schemas share the 4K local chat floor."""

    def _agent(self, *, tools, names, selection):
        from types import SimpleNamespace

        return SimpleNamespace(
            tools=tools,
            valid_tool_names=names,
            _tool_snapshot_selection=selection,
        )

    def test_exact_operator_calculator_schema_accepts_4k(self):
        from agent.agent_init import _zaur_test_calculator_context_surface_matches
        from hermes_cli.zaur_policy import TEST_TOOLSET
        from tools import toolsets

        expected_selection = toolsets.tool_selection_key([TEST_TOOLSET], None)
        direct_schema = [_calculator_tool_schema()]
        agent = self._agent(
            tools=direct_schema,
            names={"zaur_test_add"},
            selection=expected_selection,
        )
        assert _zaur_test_calculator_context_surface_matches(
            agent, direct_schema, expected_selection
        )

    def test_deferred_tool_search_surface_is_not_authorized_by_relay(self):
        from agent.agent_init import _zaur_test_calculator_context_surface_matches
        from hermes_cli.zaur_policy import TEST_TOOLSET
        from tools import toolsets

        selection = toolsets.tool_selection_key([TEST_TOOLSET], None)
        bridge_schemas = [
            {
                "type": "function",
                "function": {"name": name, "description": "fixed bridge schema"},
            }
            for name in ("tool_search", "tool_describe", "tool_call")
        ]
        agent = self._agent(
            tools=bridge_schemas,
            names={"tool_search", "tool_describe", "tool_call"},
            selection=selection,
        )
        assert not _zaur_test_calculator_context_surface_matches(
            agent, [_calculator_tool_schema()], selection
        )

    def test_calculator_context_gate_rejects_changed_or_expanded_surfaces(self):
        from agent.agent_init import _zaur_test_calculator_context_surface_matches
        from hermes_cli.zaur_policy import TEST_TOOLSET
        from tools import toolsets

        expected_selection = toolsets.tool_selection_key([TEST_TOOLSET], None)
        raw = [_calculator_tool_schema()]
        extra = {"type": "function", "function": {"name": "terminal_run"}}
        altered = _calculator_tool_schema()
        altered["function"]["parameters"]["additionalProperties"] = True
        cases = [
            (
                raw + [extra],
                {"zaur_test_add", "terminal_run"},
                expected_selection,
            ),
            (
                [altered],
                {"zaur_test_add"},
                expected_selection,
            ),
            (
                raw,
                {"zaur_test_add", "terminal_run"},
                expected_selection,
            ),
            (
                raw,
                {"zaur_test_add"},
                (frozenset(), frozenset()),
            ),
        ]
        for invalid_raw, names, selection in cases:
            agent = self._agent(tools=invalid_raw, names=names, selection=selection)
            assert not _zaur_test_calculator_context_surface_matches(
                agent, raw, expected_selection
            )

    def test_exact_approved_memory_schema_matches_its_test_surface(self, monkeypatch):
        from agent.agent_init import _zaur_test_memory_context_surface_matches
        from hermes_cli import zaur_policy
        from tools.schemas import get_tool_definitions
        from tools.toolsets import tool_selection_key

        monkeypatch.setattr(
            zaur_policy, "locked_test_memory_profile_enabled", lambda: True
        )
        selection = tool_selection_key(["memory"], None)
        raw = get_tool_definitions(
            enabled_toolsets=["memory"],
            quiet_mode=True,
            skip_tool_search_assembly=True,
        )
        assert [item["function"]["name"] for item in raw] == ["memory"]
        agent = self._agent(tools=raw, names={"memory"}, selection=selection)
        assert _zaur_test_memory_context_surface_matches(agent, raw, selection)

        extra = {"type": "function", "function": {"name": "terminal_run"}}
        expanded = self._agent(
            tools=raw + [extra],
            names={"memory", "terminal_run"},
            selection=selection,
        )
        assert not _zaur_test_memory_context_surface_matches(
            expanded, raw + [extra], selection
        )

    def test_approved_memory_profile_accepts_exact_schema_at_4k(self, monkeypatch):
        from types import SimpleNamespace

        from agent.agent_init import _enforce_minimum_context
        from hermes_cli import zaur_policy
        from tools.schemas import get_tool_definitions
        from tools.toolsets import tool_selection_key

        monkeypatch.setenv("ZAUR_TEST_MEMORY_PROFILE", "sqlite-approved")
        monkeypatch.setattr(zaur_policy, "locked_test_memory_profile_enabled", lambda: True)
        monkeypatch.setenv("ZAUR_CONFIG_FILE", "/tmp/zaur-locked-test.yaml")
        monkeypatch.setenv("ZAUR_INFERENCE_PROFILE", "macos-isolated-docker")
        config = {
            "zaur": {"security_profile": "locked-v1"},
            "model": {
                "provider": "custom",
                "default": "qwen3.5:4b",
                "base_url": "http://127.0.0.1:11435/v1",
                "context_length": 4096,
                "ollama_num_ctx": 4096,
            },
            "fallback_providers": [],
            "plugins": {"enabled": []},
            "mcp_servers": {},
        }
        schemas = get_tool_definitions(
            enabled_toolsets=["memory"],
            quiet_mode=True,
            skip_tool_search_assembly=True,
        )
        agent = SimpleNamespace(
            context_compressor=SimpleNamespace(context_length=4096),
            _ollama_num_ctx=None,
            _config_context_length=4096,
            provider="custom",
            model="qwen3.5:4b",
            base_url="http://127.0.0.1:11435/v1",
            enabled_toolsets=["memory"],
            disabled_toolsets=None,
            tools=schemas,
            valid_tool_names={"memory"},
            _tool_snapshot_selection=tool_selection_key(["memory"], None),
        )

        _enforce_minimum_context(agent, config)

        assert agent._zaur_locked_small_context_allowed is True


class TestFloorRefusalNamesTheLocalServerHonestly:
    """#87075: a local OpenAI-compatible server without /api/show (llama.cpp, vLLM) that serves a
    sub-64K window must get server-agnostic guidance — raise the server's context or set
    model.ollama_num_ctx — while a hosted route keeps the model.context_length advice."""

    def test_local_refusal_names_server_flag_and_num_ctx_key(self):
        with pytest.raises(ValueError) as exc:
            _build_agent(
                {"agent": {}, "model": {}},
                probed_ctx=32768,
                base_url="http://127.0.0.1:8422/v1",
            )
        msg = str(exc.value)
        assert "model.ollama_num_ctx" in msg

    def test_hosted_refusal_keeps_context_length_advice(self):
        with pytest.raises(ValueError, match="model.context_length") as exc:
            _build_agent(
                {"agent": {}, "model": {}},
                probed_ctx=32768,
                base_url="https://openrouter.ai/api/v1",
            )
        assert "ollama_num_ctx" not in str(exc.value)
