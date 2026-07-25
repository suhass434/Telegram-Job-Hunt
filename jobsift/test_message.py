from __future__ import annotations

import argparse
import asyncio
import logging

from telethon import TelegramClient

from .classifier import JobClassifier
from .config import BASE_DIR, load_settings
from .database import JobDatabase, dedupe_key_for
from .filters import filter_message, normalize_message
from .notifier import TelegramNotifier


LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one dummy job message through JobSift.")
    parser.add_argument("message", help="Dummy Telegram message text to classify")
    parser.add_argument(
        "--notify",
        action="store_true",
        help="Send the result to your configured Telegram bot if it is relevant",
    )
    return parser.parse_args()


async def run() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    args = parse_args()
    settings = load_settings()
    database = JobDatabase(settings.database_path)
    classifier = JobClassifier(settings, BASE_DIR / "prompts" / "system_prompt.txt")

    message = normalize_message(args.message)
    allowed, reason = filter_message(message)
    print(f"Local filter: {allowed} ({reason})")
    if not allowed:
        database.close()
        return

    classification = await classifier.classify(message)
    print(f"Gemini classification: {classification}")

    dedupe_key = dedupe_key_for(message, classification.get("apply_link"))
    if database.seen(dedupe_key):
        print("Database: duplicate test message already seen")
    else:
        database.save_processed(
            dedupe_key=dedupe_key,
            channel="manual-test",
            message_id=None,
            raw_message=message,
            classification=classification,
        )
        print("Database: saved test message")

    if args.notify and classification.get("relevant") is True:
        bot_client = TelegramClient(
            settings.bot_session_name,
            settings.telegram_api_id,
            settings.telegram_api_hash,
        )
        await bot_client.start(bot_token=settings.bot_token)
        await TelegramNotifier(bot_client, settings).send_job(classification, message)
        await bot_client.disconnect()
        print("Notifier: sent to Telegram bot")
    elif args.notify:
        print("Notifier: not sent because Gemini marked it irrelevant")

    database.close()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()

