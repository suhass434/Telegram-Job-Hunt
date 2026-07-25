from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent


@dataclass(frozen=True)
class Settings:
    telegram_api_id: int
    telegram_api_hash: str
    gemini_api_key: str
    bot_token: str
    chat_id: int | str
    channels: tuple[str, ...]
    telegram_phone: str | None
    database_path: Path
    session_name: str
    bot_session_name: str
    gemini_model: str
    request_timeout_seconds: float
    max_retry_attempts: int
    retry_base_delay_seconds: float


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _parse_channels(raw: str | None) -> tuple[str, ...]:
    if not raw:
        raise RuntimeError("Missing required environment variable: TELEGRAM_CHANNELS")
    channels = tuple(channel.strip() for channel in raw.split(",") if channel.strip())
    if not channels:
        raise RuntimeError("TELEGRAM_CHANNELS must contain at least one channel")
    return channels


def _parse_chat_id(raw: str) -> int | str:
    try:
        return int(raw)
    except ValueError:
        return raw


def load_settings(env_file: str | Path | None = None) -> Settings:
    load_dotenv(dotenv_path=env_file)

    database_path = Path(os.getenv("DATABASE_PATH", PROJECT_ROOT / "jobsift.sqlite3"))
    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path

    return Settings(
        telegram_api_id=int(_required("TELEGRAM_API_ID")),
        telegram_api_hash=_required("TELEGRAM_API_HASH"),
        gemini_api_key=_required("GEMINI_API_KEY"),
        bot_token=_required("BOT_TOKEN"),
        chat_id=_parse_chat_id(_required("CHAT_ID")),
        channels=_parse_channels(os.getenv("TELEGRAM_CHANNELS")),
        telegram_phone=os.getenv("TELEGRAM_PHONE"),
        database_path=database_path,
        session_name=os.getenv("TELEGRAM_SESSION", "jobsift"),
        bot_session_name=os.getenv("TELEGRAM_BOT_SESSION", "jobsift_bot"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        max_retry_attempts=int(os.getenv("MAX_RETRY_ATTEMPTS", "3")),
        retry_base_delay_seconds=float(os.getenv("RETRY_BASE_DELAY_SECONDS", "2")),
    )
