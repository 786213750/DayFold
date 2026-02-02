"""Tests query_tasks filters."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from agent_bot.config import get_timezone
from agent_bot.db import session_scope
from agent_bot.models import Project, Task
from agent_bot.tools import query_tasks_tool


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))
    return tmp_path


def _seed():
    tz = get_timezone()
    with session_scope() as session:
        p1 = Project(name="Work", created_at=datetime.now(tz), updated_at=datetime.now(tz))
        p2 = Project(name="Workout", created_at=datetime.now(tz), updated_at=datetime.now(tz))
        session.add(p1)
        session.add(p2)
        session.commit()
        session.refresh(p1)
        session.refresh(p2)

        t1 = Task(
            title="Apply for job",
            project="Work",
            project_id=p1.id,
            status="todo",
            priority="high",
            due_date=date(2026, 2, 1),
            updated_at=datetime(2026, 1, 1, tzinfo=tz),
        )
        t2 = Task(
            title="Gym session",
            project="Workout",
            project_id=p2.id,
            status="done",
            priority="med",
            due_date=None,
            updated_at=datetime(2026, 1, 2, tzinfo=tz),
        )
        t3 = Task(
            title="Apply to RBC",
            project="Work",
            project_id=p1.id,
            status="todo",
            priority="low",
            due_date=date(2026, 2, 2),
            updated_at=datetime(2026, 1, 3, tzinfo=tz),
        )
        session.add(t1)
        session.add(t2)
        session.add(t3)
        session.commit()


def test_query_filters_and_sort(env: Path):
    _seed()
    result = query_tasks_tool(
        filters={"project": "Work", "status": ["todo"], "text": "Apply"},
        sort=["due_date asc"],
    )
    assert result["returned"] == 2
    titles = [r["title"] for r in result["rows"]]
    assert titles == ["Apply for job", "Apply to RBC"]


def test_query_due_range(env: Path):
    _seed()
    result = query_tasks_tool(
        filters={"due_after": "2026-02-01", "include_null_due": True},
        fields=["id", "title"],
    )
    titles = {r["title"] for r in result["rows"]}
    assert "Apply to RBC" in titles


def test_query_limit_offset(env: Path):
    _seed()
    result = query_tasks_tool(filters={}, limit=1, offset=1)
    assert result["returned"] == 1


def test_query_ambiguous_project(env: Path):
    _seed()
    result = query_tasks_tool(filters={"project": "Wo"})
    assert result["error"] == "ambiguous_project"
