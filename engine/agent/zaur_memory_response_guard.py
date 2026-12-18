"""Truthful final responses for ZAUR's approval-backed memory mutations."""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any


_MUTATION_START = re.compile(
    r"^(?:(?:por favor|puedes|podrias|quiero que|me gustaria que)\s+)*(?:"
    r"recuerda|recuerde|guarda|guarde|anota|anote|apunta|apunte|"
    r"olvida|olvide|olvidar|elimina|elimine|eliminar|borra|borre|borrar|"
    r"cambia|cambie|cambiar|actualiza|actualice|actualizar|modifica|modifique|"
    r"remember|save|note|forget|delete|change|update)\b"
)
_MEMORY_SCOPE = re.compile(
    r"\b(?:memoria|memorias|recuerdo|recuerdos|perfil|preferencia|preferencias|"
    r"instruccion|instrucciones)\b"
)
_MEMORY_ADD = re.compile(
    r"\b(?:anade|anadir|anadas|anada|anadan|anadiera|anadieras|anadiesen|anadido|"
    r"agrega|agregar|agregues|agregue|agreguen|agregara|agregarias|"
    r"incorpora|incorporar|incorpores|incorpore|incorporen|"
    r"conserva|conservar|conserves|conserve|conserven|"
    r"manten|mantener|mantengas|mantenga|mantengan|"
    r"add|keep)\b"
)


def _fold(text: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(character)
    )


def is_memory_mutation_request(message: Any) -> bool:
    if not isinstance(message, str) or len(message) > 4_000:
        return False
    normalized = re.sub(r"[,;:!?]+", " ", _fold(message).strip()).lstrip("¿¡ ")
    if _MUTATION_START.match(normalized):
        return True
    return bool(_MEMORY_SCOPE.search(normalized) and _MEMORY_ADD.search(normalized))


def _current_turn_tool_results(
    messages: Any, user_message: str
) -> list[dict[str, Any]]:
    if not isinstance(messages, list):
        return []
    user_index = next(
        (
            index
            for index in range(len(messages) - 1, -1, -1)
            if isinstance(messages[index], dict)
            and messages[index].get("role") == "user"
            and messages[index].get("content") == user_message
        ),
        None,
    )
    if user_index is None:
        return []

    results: list[dict[str, Any]] = []
    for message in messages[user_index + 1 :]:
        if (
            not isinstance(message, dict)
            or message.get("role") != "tool"
            or message.get("tool_name") != "memory"
        ):
            continue
        content = message.get("content")
        if not isinstance(content, str):
            continue
        try:
            parsed, _end = json.JSONDecoder().raw_decode(content.lstrip())
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(parsed, dict):
            results.append(parsed)
    return results


def unconfirmed_memory_mutation_reply(user_message: Any, messages: Any) -> str | None:
    """Return a safe response when a memory change lacks a successful native result.

    A staged result is authoritative only for stating that approval is still pending;
    it never claims the memory changed. ``None`` means the native tool confirmed an
    applied operation or the request is outside this guard's narrow intent matcher.
    """
    if not is_memory_mutation_request(user_message):
        return None
    if not isinstance(user_message, str):
        return "No he realizado el cambio: no se confirmó ninguna operación de memoria."

    results = _current_turn_tool_results(messages, user_message)
    clarification = next(
        (
            result.get("message")
            for result in reversed(results)
            if result.get("clarification_required") is True
            and isinstance(result.get("message"), str)
        ),
        None,
    )
    if clarification:
        return clarification

    staged = [
        result
        for result in results
        if result.get("success") is True and result.get("staged") is True
    ]
    if staged:
        pending_id = staged[-1].get("pending_id")
        reference = f" (referencia {pending_id})" if isinstance(pending_id, str) else ""
        return (
            f"He preparado una propuesta de cambio de memoria{reference}. "
            "Sigue pendiente de aprobación; el dato aún no se ha modificado."
        )

    if results and results[-1].get("success") is True:
        return None

    return (
        "No he realizado el cambio: la herramienta de memoria no confirmó la operación. "
        "El dato permanece sin cambios."
    )
