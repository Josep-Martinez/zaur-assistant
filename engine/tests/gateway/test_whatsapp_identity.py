"""Pure phone normalization for official WhatsApp Cloud, with no legacy LID lookup."""

import json

from gateway.authz_mixin import _principal_matches_allowlist
from gateway.config import Platform
from gateway.profile_routing import _whatsapp_user_chat_ids_match
from gateway.session import SessionSource, build_session_key
from gateway.whatsapp_identity import canonical_whatsapp_identifier, normalize_whatsapp_identifier


def test_phone_jid_normalization_is_pure_and_preserves_non_phone_ids(tmp_path, monkeypatch):
    # A legacy Baileys mapping must not change a Cloud identity or authorize its phone.
    legacy = tmp_path / "platforms" / "whatsapp" / "session"
    legacy.mkdir(parents=True)
    (legacy / "lid-mapping-999999999999999.json").write_text(
        json.dumps("15551234567@s.whatsapp.net"), encoding="utf-8"
    )
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))

    lid = "999999999999999@lid"
    source = SessionSource(
        platform=Platform.WHATSAPP_CLOUD, user_id=lid, chat_id="120363@g.us", chat_type="group"
    )
    assert normalize_whatsapp_identifier("+1 (555) 123-4567") == "15551234567"
    assert canonical_whatsapp_identifier("15551234567@s.whatsapp.net") == "15551234567"
    assert canonical_whatsapp_identifier(lid) == lid
    assert _principal_matches_allowlist(source, lid, {"15551234567"}) is False
    assert _whatsapp_user_chat_ids_match("whatsapp_cloud", lid, "15551234567") is False


def test_cloud_phone_jid_matches_normalized_allowlist_without_home_state(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    source = SessionSource(
        platform=Platform.WHATSAPP_CLOUD,
        user_id="15551234567@s.whatsapp.net",
        chat_id="15551234567@c.us",
        chat_type="dm",
    )
    assert _principal_matches_allowlist(source, source.user_id, {"+1 (555) 123-4567"}) is True
    assert build_session_key(source).endswith(":15551234567")
