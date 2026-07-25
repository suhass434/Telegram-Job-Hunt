from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
CHANNELS_FILE = PROJECT_ROOT / "channels.txt"


class ConfigError(RuntimeError):
    """Raised when required runtime configuration is missing or invalid."""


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
        raise ConfigError(f"Missing required environment variable: {name}")
    return value


def _normalize_channel(raw: str) -> str:
    channel = raw.strip()
    if channel.startswith("https://t.me/"):
        channel_name = channel.removeprefix("https://t.me/").strip("/")
        if channel_name and not channel_name.startswith("+"):
            return f"@{channel_name}"
    return channel


def _load_channels(path: Path = CHANNELS_FILE) -> tuple[str, ...]:
    if not path.exists():
        raise ConfigError(f"Missing channels file: {path}")

    channels: list[str] = []
    seen: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        channel = _normalize_channel(stripped)
        dedupe_key = channel.lower()
        if dedupe_key not in seen:
            channels.append(channel)
            seen.add(dedupe_key)

    if not channels:
        raise ConfigError(f"No Telegram channels found in {path}")
    return tuple(channels)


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
        channels=_load_channels(),
        telegram_phone=os.getenv("TELEGRAM_PHONE"),
        database_path=database_path,
        session_name=os.getenv("TELEGRAM_SESSION", "jobsift"),
        bot_session_name=os.getenv("TELEGRAM_BOT_SESSION", "jobsift_bot"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        max_retry_attempts=int(os.getenv("MAX_RETRY_ATTEMPTS", "3")),
        retry_base_delay_seconds=float(os.getenv("RETRY_BASE_DELAY_SECONDS", "2")),
    )
