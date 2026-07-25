from __future__ import annotations

import asyncio
import logging
import signal

from .classifier import JobClassifier
from .config import BASE_DIR, ConfigError, load_settings
from .database import JobDatabase
from .telegram_listener import TelegramJobListener


LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)


async def run() -> None:
    configure_logging()
    logger = logging.getLogger(__name__)
    try:
        settings = load_settings()
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        return
    database = JobDatabase(settings.database_path)
    classifier = JobClassifier(settings, BASE_DIR / "prompts" / "system_prompt.txt")
    listener = TelegramJobListener(settings, database, classifier)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    logger.info("JobSift startup complete")
    listener_task = asyncio.create_task(listener.start())

    try:
        await stop_event.wait()
    finally:
        logger.info("Shutting down JobSift")
        listener_task.cancel()
        await asyncio.gather(listener_task, return_exceptions=True)
        await listener.disconnect()
        database.close()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
