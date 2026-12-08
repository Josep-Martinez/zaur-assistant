"""Pure identity normalization for the official WhatsApp Cloud API.

Cloud webhooks identify people by phone number. This module deliberately does not read Hermes
homes, bridge state, or historical Baileys LID mapping files: an allowlist must not gain identities
from files written by a removed transport.
"""

from __future__ import annotations

import re
from typing import Optional

_BARE_PHONE_RE = re.compile(r"^\+?[\d\s().\-]+$")


def normalize_whatsapp_identifier(value: str) -> str:
    """Normalize a Cloud phone number/JID without equating LIDs or non-user JIDs.

    Bare phone numbers and ``@s.whatsapp.net`` / ``@c.us`` phone JIDs normalize to digits.
    LIDs, groups, broadcasts, and unknown identifiers remain distinct verbatim values.
    """
    raw = str(value or "").strip()
    if not raw:
        return ""
    if "@" in raw:
        user, _, domain = raw.partition("@")
        if domain.lower() not in {"s.whatsapp.net", "c.us"}:
            return raw
        raw = user.split(":", 1)[0]
    if not _BARE_PHONE_RE.fullmatch(raw):
        return str(value or "").strip()
    digits = re.sub(r"\D+", "", raw)
    return digits or str(value or "").strip()


def canonical_whatsapp_identifier(identifier: str) -> str:
    """Stable Cloud identity for session keys; never consults legacy transport state."""
    return normalize_whatsapp_identifier(identifier)


def to_whatsapp_jid(value: str) -> str:
    """Convert a bare phone number to a WhatsApp phone JID; preserve qualified IDs."""
    if not value:
        return ""
    normalized = str(value).strip()
    if "@" in normalized:
        return normalized
    digits = normalize_whatsapp_identifier(normalized)
    if digits.isdigit():
        return f"{digits}@s.whatsapp.net"
    return normalized


def normalize_whatsapp_mention_jid(value: str) -> str:
    """Return a numeric phone JID suitable for a mention, or ``""`` for other identities."""
    jid = to_whatsapp_jid(value)
    user, separator, domain = jid.partition("@")
    return jid if separator and user.isascii() and user.isdigit() and domain in {"s.whatsapp.net", "c.us"} else ""
