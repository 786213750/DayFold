"""Tests project stats queries."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from agent_bot.config import get_timezone
from agent_bot.db import session_scope
from agent_bot.models import Project, Task
from agent_bot.tools import project_stats_tool


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))
    return tmp_path


def test_project_stats_counts(env: Path):
    tz = get_timezone()
    with session_scope() as session:
        p = Project(name="Coding", created_at=datetime.now(tz), updated_at=datetime.now(tz))
        session.add(p)
        session.commit()
        session.refresh(p)

        session.add(
            Task(
                title="Todo task",
                project="Coding",
                project_id=p.id,
                status="todo",
                priority="med",
                due_date=date(2026, 2, 1),
            )
        )
        session.add(
            Task(
                title="Done task",
                project="Coding",
                project_id=p.id,
                status="done",
                priority="low",
                completed_at=datetime.now(tz) - timedelta(days=2),
            )
        )
        session.add(
            Task(
                title="Canceled task",
                project="Coding",
                project_id=p.id,
                status="canceled",
            )
        )
        session.commit()

    stats = project_stats_tool(project="Coding", date_iso="2026-02-01", is_today=True)
    assert stats["todo_count"] == 1
    assert stats["done_count"] == 1
    assert stats["canceled_count"] == 1
    assert stats["due_today_count"] == 1
