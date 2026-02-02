"""Tests tool implementations."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from agent_bot.db import session_scope
from agent_bot.models import Task
from agent_bot.tools import (
    complete_task_tool,
    create_task_tool,
    get_brief_tool,
    get_current_datetime_tool,
    modify_task_tool,
    remove_task_tool,
)


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path))
    monkeypatch.setenv("DAILY_DIR", "Daily")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))
    monkeypatch.setenv("TIMEZONE", "America/Vancouver")
    return tmp_path


def test_tool_task_create_and_complete(env: Path):
    result = create_task_tool(
        title="Buy groceries",
        project="Home",
        priority="med",
        due_date="2026-01-28",
        tags="errands,food",
    )
    assert result["task_id"] is not None

    with session_scope() as session:
        task = session.get(Task, result["task_id"])
        assert task is not None
        assert task.title == "Buy groceries"

    done = complete_task_tool(task_id=result["task_id"])
    assert done["status"] == "done"


def test_tool_modify_and_remove(env: Path):
    result = create_task_tool(title="Draft doc", project="Daily Tasks")
    task_id = result["task_id"]
    modified = modify_task_tool(task_id=task_id, title="Draft doc v2")
    assert modified["title"] == "Draft doc v2"
    removed = remove_task_tool(task_id=task_id)
    assert removed["status"] == "canceled"


def test_tool_get_brief(env: Path):
    today = date.today()
    brief = get_brief_tool(date_iso=today.isoformat(), is_today=True)
    assert "Dayfold Brief" in brief["summary"]


def test_tool_current_datetime(env: Path):
    now = get_current_datetime_tool()
    assert "now_iso" in now
    assert "date" in now
    assert "time" in now
    assert now["timezone"]
