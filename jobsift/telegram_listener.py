from __future__ import annotations

import asyncio
import logging

from telethon import TelegramClient, events
from telethon.errors import RPCError

from .classifier import JobClassifier
from .config import Settings
from .database import JobDatabase, dedupe_key_for
from .filters import filter_message, normalize_message
from .notifier import TelegramNotifier


LOGGER = logging.getLogger(__name__)


class TelegramJobListener:
    def __init__(
        self,
        settings: Settings,
        database: JobDatabase,
        classifier: JobClassifier,
    ) -> None:
        self.settings = settings
        self.database = database
        self.classifier = classifier
        self.user_client = TelegramClient(
            settings.session_name,
            settings.telegram_api_id,
            settings.telegram_api_hash,
        )
        self.bot_client = TelegramClient(
            settings.bot_session_name,
            settings.telegram_api_id,
            settings.telegram_api_hash,
        )
        self.notifier = TelegramNotifier(self.bot_client, settings)

    async def start(self) -> None:
        self.user_client.add_event_handler(
            self._handle_new_message,
            events.NewMessage(chats=list(self.settings.channels)),
        )

        while True:
            try:
                LOGGER.info("Connecting to Telegram")
                if not self.settings.telegram_phone:
                    raise RuntimeError("Missing TELEGRAM_PHONE. Set it to your Telegram account phone number.")

                LOGGER.info("Starting notification bot session")
                await asyncio.wait_for(
                    self.bot_client.start(bot_token=self.settings.bot_token),
                    timeout=self.settings.request_timeout_seconds,
                )
                LOGGER.info("Notification bot session started")

                LOGGER.info("Starting channel reader user session")
                await asyncio.wait_for(
                    self.user_client.start(phone=self.settings.telegram_phone),
                    timeout=self.settings.request_timeout_seconds,
                )
                user = await self.user_client.get_me()
                if getattr(user, "bot", False):
                    raise RuntimeError(
                        "The listener session is logged in as a bot. "
                        "Use your Telegram phone number for TELEGRAM_PHONE so JobSift can read channels."
                    )
                LOGGER.info("Channel reader session started as %s", getattr(user, "username", None) or getattr(user, "id", "unknown"))
                LOGGER.info("Listening to channels: %s", ", ".join(self.settings.channels))
                await self.user_client.run_until_disconnected()
            except TimeoutError:
                LOGGER.exception("Telegram startup timed out")
                raise
            except (ConnectionError, OSError, RPCError) as exc:
                LOGGER.exception("Telegram disconnected or failed: %s", exc)
                await asyncio.sleep(self.settings.retry_base_delay_seconds)
            except RuntimeError:
                LOGGER.exception("Telegram listener cannot start")
                raise
            except asyncio.CancelledError:
                LOGGER.info("Telegram listener cancelled")
                raise

    async def _handle_new_message(self, event: events.NewMessage.Event) -> None:
        text = event.raw_text
        channel = self._channel_name(event)
        message_id = getattr(event.message, "id", None)

        if not text:
            LOGGER.info("Ignoring media-only message from %s", channel)
            return

        normalized = normalize_message(text)
        LOGGER.info("Incoming message from %s id=%s", channel, message_id)

        allowed, reason = filter_message(normalized)
        if not allowed:
            LOGGER.info("Filtered message from %s id=%s: %s", channel, message_id, reason)
            return

        raw_dedupe_key = dedupe_key_for(normalized)
        if self.database.seen(raw_dedupe_key):
            LOGGER.info("Duplicate message hash from %s id=%s", channel, message_id)
            return

        try:
            classification = await self.classifier.classify(normalized)
        except RuntimeError:
            LOGGER.exception("API failures exhausted for %s id=%s", channel, message_id)
            return

        dedupe_key = dedupe_key_for(normalized, classification.get("apply_link"))
        if self.database.seen(dedupe_key):
            LOGGER.info("Duplicate job detected from %s id=%s", channel, message_id)
            return

        self.database.save_processed(
            dedupe_key=dedupe_key,
            channel=channel,
            message_id=message_id,
            raw_message=normalized,
            classification=classification,
        )

        if classification.get("relevant") is True:
            await self.notifier.send_job(classification, normalized)
        else:
            LOGGER.info("Classifier ignored %s id=%s: %s", channel, message_id, classification.get("reason"))

    @staticmethod
    def _channel_name(event: events.NewMessage.Event) -> str:
        chat = getattr(event, "chat", None)
        username = getattr(chat, "username", None)
        title = getattr(chat, "title", None)
        return username or title or "unknown"

    async def disconnect(self) -> None:
        await self.user_client.disconnect()
        await self.bot_client.disconnect()
