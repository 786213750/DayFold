"""Tests brief generation."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from agent_bot.db import session_scope
from agent_bot.models import Task
from agent_bot.tools import get_brief_tool


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(vault))
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))
    monkeypatch.setenv("TIMEZONE", "America/Vancouver")
    return vault


def _insert_tasks(target: date):
    with session_scope() as session:
        session.add(
            Task(
                title="Overdue task",
                project="Inbox",
                status="todo",
                priority="high",
                due_date=target - timedelta(days=2),
            )
        )
        session.add(
            Task(
                title="Due today",
                project="Inbox",
                status="todo",
                priority="med",
                due_date=target,
            )
        )
        session.add(
            Task(
                title="Undated task",
                project="Inbox",
                status="todo",
                priority="high",
                due_date=None,
            )
        )
        session.commit()


def test_get_brief_includes_overdue_when_today(env: Path):
    target = date(2026, 1, 30)
    _insert_tasks(target)
    result = get_brief_tool(date_iso=target.isoformat(), is_today=True)
    text = result["summary"]
    assert "Overdue" in text
    assert "Overdue task" in text
    assert "Due today" in text


def test_get_brief_excludes_overdue_when_future(env: Path):
    target = date(2026, 1, 30)
    _insert_tasks(target)
    result = get_brief_tool(date_iso=target.isoformat(), is_today=False)
    text = result["summary"]
    assert "Overdue" not in text
    assert "Overdue task" not in text


def test_get_brief_no_obsidian_writes(env: Path):
    daily = env / f"{date.today().isoformat()}.md"
    daily.write_text("Test", encoding="utf-8")
    before = daily.stat().st_mtime
    get_brief_tool(date_iso=date.today().isoformat(), is_today=True)
    after = daily.stat().st_mtime
    assert before == after
