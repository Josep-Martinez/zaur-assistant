"""Deterministic short-circuit for supported ZAUR memory questions."""

from __future__ import annotations

from types import SimpleNamespace
import json

from agent import conversation_loop
from agent.inline_tool_executors import InlineToolContext, _memory
from agent.memory_manager import MemoryManager


def test_supported_memory_answer_uses_normal_finalizer_and_stream(monkeypatch):
    answer = "No tengo una preferencia de asiento guardada. No voy a adivinar."
    events = []
    manager = SimpleNamespace(
        resolve_supported_question=lambda query: (
            events.append(("resolve", query)) or answer
        )
    )
    agent = SimpleNamespace(
        _memory_manager=manager,
        _reset_stream_delivery_tracking=lambda: events.append(("reset", None)),
        _deliver_to_stream_callbacks=lambda text: (
            events.append(("deliver", text)) or True
        ),
        _record_streamed_assistant_text=lambda text: events.append(("record", text)),
    )
    state = SimpleNamespace(
        original_user_message="¿Qué asiento debería elegir para mi próximo viaje?",
        _should_review_memory=True,
    )
    monkeypatch.setattr(
        conversation_loop,
        "_finalize_from_state",
        lambda _agent, loop_state: {"final_response": loop_state.final_response},
    )

    result = conversation_loop._resolve_supported_memory_turn(agent, state)

    assert result == {"final_response": answer}
    assert state._should_review_memory is False
    assert state._turn_exit_reason == "text_response(zaur_memory_resolver)"
    assert events == [
        ("resolve", "¿Qué asiento debería elegir para mi próximo viaje?"),
        ("reset", None),
        ("deliver", answer),
        ("record", answer),
    ]


def test_unsupported_memory_question_falls_through_to_model(monkeypatch):
    manager = SimpleNamespace(resolve_supported_question=lambda _query: None)
    agent = SimpleNamespace(_memory_manager=manager)
    state = SimpleNamespace(original_user_message="¿Qué recuerdas sobre este proyecto?")
    monkeypatch.setattr(
        conversation_loop,
        "_finalize_from_state",
        lambda *_args: (_ for _ in ()).throw(AssertionError("must fall through")),
    )

    assert conversation_loop._resolve_supported_memory_turn(agent, state) is None


def test_memory_mutation_is_never_short_circuited_as_a_read():
    calls = []
    manager = SimpleNamespace(
        resolve_supported_question=lambda query: (
            calls.append(query)
            or "No tengo una preferencia de asiento guardada. No voy a adivinar."
        )
    )
    agent = SimpleNamespace(_memory_manager=manager)
    state = SimpleNamespace(
        original_user_message=(
            "Añade a mis preferencias personales que cuando viajo prefiero "
            "sentarme junto a la ventana."
        )
    )

    assert conversation_loop._resolve_supported_memory_turn(agent, state) is None
    assert calls == []

def test_memory_inline_dispatch_uses_explicit_owner_mutation_proposal(monkeypatch):
    old_entry = "Prefiero sentarme junto a la ventana cuando viajo."
    proposal = {
        "status": "proposal",
        "arguments": {
            "target": "user",
            "operations": [
                {
                    "action": "patch",
                    "old_text": old_entry,
                    "content": "Prefiero sentarme junto al pasillo cuando viajo.",
                }
            ],
        },
    }
    calls = []
    manager = SimpleNamespace(
        resolve_supported_mutation=lambda query: (
            proposal if "Cambia" in query else None
        ),
        notify_memory_tool_write=lambda result, args, **kwargs: calls.append(
            ("notify", result, args)
        ),
    )
    agent = SimpleNamespace(
        _memory_store=object(),
        _memory_manager=manager,
        _build_memory_write_metadata=lambda **kwargs: {},
    )
    monkeypatch.setattr(
        "agent.inline_tool_executors._call_tool",
        lambda module, func, args, specs, **fixed: (
            calls.append(("tool", args.copy()))
            or '{"success":true,"staged":true,"pending_id":"synthetic-id"}'
        ),
    )
    context = InlineToolContext(
        effective_task_id="synthetic-task",
        tool_call_id="synthetic-call",
        messages=[
            {
                "role": "user",
                "content": "Cambia mi preferencia de asiento: ahora prefiero sentarme junto al pasillo.",
            }
        ],
    )

    result = _memory(
        agent,
        {
            "target": "user",
            "operations": [
                {
                    "action": "add",
                    "content": "Prefiero sentarme junto al pasillo cuando viajo.",
                }
            ],
        },
        context,
    )

    assert calls[0] == ("tool", proposal["arguments"])
    parsed = json.loads(result)
    assert parsed["staged"] is True
    assert parsed["resolved_from_explicit_owner_request"] is True
    assert calls[1][0] == "notify"


def test_memory_inline_dispatch_refuses_ambiguous_intent_without_writing(monkeypatch):
    manager = SimpleNamespace(
        resolve_supported_mutation=lambda _query: {
            "status": "clarify",
            "message": "No he cambiado nada: el recuerdo es ambiguo.",
        },
        notify_memory_tool_write=lambda *_args, **_kwargs: None,
    )
    agent = SimpleNamespace(_memory_manager=manager)
    called = []
    monkeypatch.setattr(
        "agent.inline_tool_executors._call_tool",
        lambda *_args, **_kwargs: called.append(True),
    )
    context = InlineToolContext(
        effective_task_id="synthetic-task",
        messages=[
            {
                "role": "user",
                "content": "Olvida mi preferencia de asiento cuando viajo.",
            }
        ],
    )

    result = _memory(
        agent,
        {"target": "user", "operations": [{"action": "add", "content": "seat aisle"}]},
        context,
    )

    assert called == []
    assert json.loads(result)["clarification_required"] is True


def test_memory_manager_mutation_proposal_uses_bound_zaur_provider_only(monkeypatch):
    proposal = {"status": "proposal", "arguments": {"target": "user"}}
    provider = SimpleNamespace(
        name="zaur_sqlite",
        resolve_supported_mutation=lambda query: (
            proposal if "Cambia" in query else None
        ),
    )
    other_provider = SimpleNamespace(
        name="other",
        resolve_supported_mutation=lambda _query: {
            "status": "proposal",
            "arguments": {"target": "memory"},
        },
    )
    manager = MemoryManager.__new__(MemoryManager)
    manager._agent_context = "primary"
    manager._bound_scope = {"synthetic": "owner"}
    manager._providers = [other_provider, provider]
    monkeypatch.setattr(
        manager, "_owner_allows", lambda hook: hook == "resolve_memory_mutation"
    )

    assert (
        manager.resolve_supported_mutation(
            "Cambia mi preferencia de asiento: ahora prefiero pasillo."
        )
        == proposal
    )
    assert manager.resolve_supported_mutation("Unrelated question") is None
    manager._agent_context = "subagent"
    assert (
        manager.resolve_supported_mutation(
            "Cambia mi preferencia de asiento: ahora prefiero pasillo."
        )
        is None
    )
