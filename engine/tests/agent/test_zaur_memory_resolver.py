"""Deterministic short-circuit for supported ZAUR memory questions."""

from __future__ import annotations

from types import SimpleNamespace

from agent import conversation_loop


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
