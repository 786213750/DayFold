"""Obsidian append-only logging helpers."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from agent_bot.config import get_obsidian_vault_path


def _require_vault() -> Path:
    vault = get_obsidian_vault_path()
    if vault is None:
        raise RuntimeError(
            "Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file."
        )
    return vault


def log_task_created(task, *, due_str: str | None, note_date: date | None = None):
    _require_vault()
    return None, None


def log_task_completed(task, *, note_date: date | None = None):
    _require_vault()
    return None, None


def log_task_canceled(task, *, note_date: date | None = None):
    _require_vault()
    return None, None
