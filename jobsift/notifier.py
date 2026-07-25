from __future__ import annotations

import html
import logging
from typing import Any

from telethon import TelegramClient

from .config import Settings


LOGGER = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, client: TelegramClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    async def send_job(self, classification: dict[str, Any], original_message: str) -> None:
        message = self._format_message(classification, original_message)
        await self.client.send_message(
            entity=self.settings.chat_id,
            message=message,
            parse_mode="html",
        )
        LOGGER.info("Notification sent for %s - %s", classification.get("company"), classification.get("role"))

    @staticmethod
    def _format_message(classification: dict[str, Any], original_message: str) -> str:
        lines = [
            "<b>JobSift match</b>",
            "",
            f"<b>Company:</b> {html.escape(classification.get('company') or 'Unknown')}",
            f"<b>Role:</b> {html.escape(classification.get('role') or 'Unknown')}",
            f"<b>Experience:</b> {html.escape(classification.get('experience') or 'Not specified')}",
            f"<b>Location:</b> {html.escape(classification.get('location') or 'Not specified')}",
            f"<b>Priority:</b> {html.escape(classification.get('priority') or 'LOW')}",
            f"<b>Reason:</b> {html.escape(classification.get('reason') or '')}",
        ]

        apply_link = classification.get("apply_link")
        if apply_link:
            lines.append(f"<b>Apply:</b> {html.escape(apply_link)}")

        lines.extend(
            [
                "",
                "<b>Original message:</b>",
                html.escape(original_message[:3500]),
            ]
        )
        return "\n".join(lines)

