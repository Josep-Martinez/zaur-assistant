"""Truthful mutation claims and held streaming for ZAUR memory requests."""

from __future__ import annotations

import json

from agent import conversation_loop
from agent.stream_delivery import StreamDeliveryMixin
from agent.zaur_memory_response_guard import (
    is_memory_mutation_request,
    unconfirmed_memory_mutation_reply,
)


def _tool_result(result: dict) -> dict:
    return {
        "role": "tool",
        "tool_name": "memory",
        "content": json.dumps(result, ensure_ascii=False)
        + "\n\n[Tool loop warning: duplicate call]",
    }


def test_mutation_intents_do_not_match_memory_questions():
    assert is_memory_mutation_request("¿Recuerdas dónde me gusta sentarme?") is False
    assert is_memory_mutation_request("¿Qué preferencias tienes guardadas?") is False
    assert is_memory_mutation_request("Recuerda que prefiero la ventana.") is True
    assert is_memory_mutation_request("Por favor, olvida esa preferencia.") is True
    assert is_memory_mutation_request("¿Podrías eliminar esa preferencia?") is True
    assert (
        is_memory_mutation_request(
            "Añade a mis preferencias personales que cuando viajo prefiero sentarme junto a la ventana."
        )
        is True
    )
    assert (
        is_memory_mutation_request(
            "Quiero que añadas a mis preferencias que en los viajes elijo ventana."
        )
        is True
    )
    assert (
        is_memory_mutation_request(
            "¿Te importaría añadir a mi perfil que prefiero la ventana al viajar?"
        )
        is True
    )
    assert is_memory_mutation_request("Añade dos artículos a la lista de compra.") is False


def test_unconfirmed_or_failed_mutation_cannot_claim_success():
    user = "Olvida mi preferencia sobre el asiento."
    messages = [
        {"role": "user", "content": user},
        _tool_result({"success": False, "error": "no exact match"}),
        {"role": "assistant", "content": "La preferencia se ha eliminado."},
    ]
    reply = unconfirmed_memory_mutation_reply(user, messages)
    assert reply is not None
    assert "No he realizado el cambio" in reply

    assert unconfirmed_memory_mutation_reply(user, [messages[0]]) is not None


def test_staged_mutation_response_says_approval_is_pending():
    user = "Recuerda que prefiero la ventana."
    messages = [
        {"role": "user", "content": user},
        _tool_result({"success": True, "staged": True, "pending_id": "a1b2c3d4"}),
    ]
    reply = unconfirmed_memory_mutation_reply(user, messages)
    assert reply is not None
    assert "a1b2c3d4" in reply
    assert "pendiente de aprobación" in reply
    assert (
        unconfirmed_memory_mutation_reply(
            user,
            [
                messages[0],
                _tool_result({"success": True, "staged": False}),
            ],
        )
        is None
    )


def test_finalizer_rewrites_unverified_claim_before_delivery(monkeypatch):
    user = "Olvida mi preferencia sobre el asiento."
    delivered = []
    state = type("State", (), {})()
    state.original_user_message = user
    state.messages = [
        {"role": "user", "content": user},
        {"role": "assistant", "content": "Ya la he eliminado."},
    ]
    state.final_response = "Ya la he eliminado."
    state._turn_exit_reason = "text_response"
    agent = type("Agent", (), {})()
    agent._zaur_memory_mutation_stream_hold = True
    agent._deliver_to_stream_callbacks = lambda text: delivered.append(text) or True
    agent._record_streamed_assistant_text = lambda text: delivered.append(
        f"record:{text}"
    )
    agent._reset_stream_delivery_tracking = lambda: delivered.append("reset")

    def fake_finalize(agent, final_response):
        return {"final_response": final_response}

    monkeypatch.setattr(conversation_loop, "finalize_turn", fake_finalize)

    result = conversation_loop._finalize_from_state(agent, state)

    assert "No he realizado el cambio" in result["final_response"]
    assert state.messages[-1]["content"] == result["final_response"]
    assert delivered == [
        "reset",
        result["final_response"],
        f"record:{result['final_response']}",
    ]
    assert agent._zaur_memory_mutation_stream_hold is False


def test_stream_delivery_buffers_mutation_text_until_guarded_final():
    delivered = []

    class Agent(StreamDeliveryMixin):
        _zaur_memory_mutation_stream_hold = True
        _hold_stream = False
        stream_delta_callback = staticmethod(lambda text: delivered.append(text))
        _stream_callback = None

    agent = Agent()
    assert agent._deliver_to_stream_callbacks("La he borrado.") is False
    assert delivered == []
    agent._zaur_memory_mutation_stream_hold = False
    assert agent._deliver_to_stream_callbacks("No se ha aplicado.") is True
    assert delivered == ["No se ha aplicado."]

def test_native_memory_clarification_is_returned_without_claiming_a_change():
    user = "Olvida mi preferencia sobre el asiento."
    message = "No he cambiado nada: hay más de un recuerdo. ¿Cuál quieres olvidar?"
    reply = unconfirmed_memory_mutation_reply(
        user,
        [
            {"role": "user", "content": user},
            _tool_result(
                {
                    "success": False,
                    "clarification_required": True,
                    "message": message,
                }
            ),
        ],
    )
    assert reply == message
