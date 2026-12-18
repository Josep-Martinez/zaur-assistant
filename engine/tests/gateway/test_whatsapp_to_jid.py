"""Pure formatting tests for gateway.whatsapp_identity.to_whatsapp_jid.

This helper performs no network or legacy-session lookup: it formats a bare phone as
``<digits>@s.whatsapp.net`` and preserves already qualified identifiers.
"""

import pytest

from gateway.whatsapp_identity import to_whatsapp_jid


class TestToWhatsappJid:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            # bare phone numbers → user JID
            ("+50766715226", "50766715226@s.whatsapp.net"),
            ("50766715226", "50766715226@s.whatsapp.net"),
            # human-formatted phone numbers get stripped to digits
            ("+1 (555) 123-4567", "15551234567@s.whatsapp.net"),
            ("+1.555.123.4567", "15551234567@s.whatsapp.net"),
        ],
    )
    def test_bare_phone_becomes_user_jid(self, raw, expected):
        assert to_whatsapp_jid(raw) == expected

    @pytest.mark.parametrize(
        "jid",
        [
            "50766715226@s.whatsapp.net",  # already a user JID
            "123456789-987654321@g.us",    # group JID
            "130631430344750@lid",         # linked identity
            "status@broadcast",            # broadcast pseudo-chat
            "123@newsletter",              # channel/newsletter
        ],
    )
    def test_fully_qualified_jid_passes_through(self, jid):
        assert to_whatsapp_jid(jid) == jid


