"""Inert test adapter for gateway contracts that need a WhatsApp-shaped source.

This never registers as a production platform or opens network/process resources. The
official WhatsApp Cloud integration has its own integration tests.
"""

from __future__ import annotations

from typing import Any, Optional

from gateway.config import Platform, PlatformConfig
from gateway.platforms.base import BasePlatformAdapter, SendResult
from gateway.platforms.event import MessageEvent
from gateway.platforms.whatsapp_common import WhatsAppBehaviorMixin, _get_wsecret


class SyntheticWhatsAppAdapter(WhatsAppBehaviorMixin, BasePlatformAdapter):
    """No-I/O transport used only by tests for shared WhatsApp policy and gateway paths."""

    name = "synthetic_whatsapp"
    own_access_policy = True

    def __init__(self, config: Optional[PlatformConfig] = None, platform: Platform = Platform.WHATSAPP_CLOUD):
        config = config or PlatformConfig(enabled=True, extra={})
        super().__init__(config, platform)
        self._reply_prefix = config.extra.get("reply_prefix")
        self._dm_policy = str(config.extra.get("dm_policy", "pairing")).strip().lower()
        self._group_policy = str(config.extra.get("group_policy", "pairing")).strip().lower()
        # This fixture covers upstream WhatsApp-shaped gateway contracts only;
        # ZAUR does not ship or enable a WhatsApp channel.
        allowlist_env = "WHATSAPP_CLOUD_ALLOWED_USERS"
        raw_allow = self._select_dm_allowlist(config.extra, (allowlist_env,), _get_wsecret)
        self._allow_from = self._coerce_allow_list(raw_allow)
        self._group_allow_from = self._coerce_allow_list(
            config.extra.get("group_allow_from", _get_wsecret("WHATSAPP_GROUP_ALLOWED_USERS")),
        )
        self._mention_patterns = self._compile_mention_patterns()
        self._free_response_chats = self._whatsapp_free_response_chats()
        self._configure_text_batch_delays()

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        return True

    async def disconnect(self) -> None:
        return None

    async def send(
        self,
        chat_id: str,
        content: str,
        reply_to: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> SendResult:
        return SendResult(success=True, message_id="synthetic")

    async def get_chat_info(self, chat_id: str) -> dict[str, Any]:
        return {"name": chat_id, "type": "dm"}
