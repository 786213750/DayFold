"""Environment configuration and defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    obsidian_vault_path: str | None
    daily_dir: str
    timezone: str
    db_path: str
    openai_api_key: str | None
    model: str


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        obsidian_vault_path=os.getenv("OBSIDIAN_VAULT_PATH") or None,
        daily_dir=os.getenv("DAILY_DIR", "Daily"),
        timezone=os.getenv("TIMEZONE", "America/Vancouver"),
        db_path=os.getenv("DB_PATH", "./data/agent.db"),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        model=os.getenv("MODEL", "gpt-4o-mini"),
    )


def get_timezone() -> ZoneInfo:
    return ZoneInfo(load_settings().timezone)


def get_db_path() -> Path:
    settings = load_settings()
    db_path = Path(settings.db_path)
    if not db_path.is_absolute():
        db_path = Path.cwd() / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def require_obsidian_vault_path() -> Path:
    settings = load_settings()
    if not settings.obsidian_vault_path:
        raise RuntimeError(
            "Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file."
        )
    return Path(settings.obsidian_vault_path)


def get_obsidian_vault_path() -> Path | None:
    settings = load_settings()
    if not settings.obsidian_vault_path:
        return None
    return Path(settings.obsidian_vault_path)


def get_daily_dir() -> str:
    return load_settings().daily_dir


def require_openai_api_key() -> str:
    settings = load_settings()
    if not settings.openai_api_key:
        raise RuntimeError(
            "Missing OPENAI_API_KEY. Set it in your environment or .env file."
        )
    return settings.openai_api_key


def get_model() -> str:
    return load_settings().model
