"""Tests task store functions."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_bot.db import session_scope  # noqa: E402
from agent_bot.task_store import (  # noqa: E402
    cancel_task,
    complete_task,
    create_task,
    list_open_tasks_for_today_brief,
)


@pytest.fixture()
def db_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))


def test_task_crud_and_brief_ordering(db_tmp):
    with session_scope() as session:
        t1 = create_task(session, title="A", project="P", priority="low")
        t2 = create_task(session, title="B", project="P", priority="high", due_date=date(2026, 1, 29))
        t3 = create_task(session, title="C", project="P", priority="high", due_date=date(2026, 1, 28))

        tasks = list_open_tasks_for_today_brief(session, limit=5)
        assert [t.id for t in tasks][:3] == [t3.id, t2.id, t1.id]

        done = complete_task(session, task_id=t3.id)
        assert done.status == "done"

        tasks2 = list_open_tasks_for_today_brief(session, limit=5)
        assert t3.id not in [t.id for t in tasks2]

        canceled = cancel_task(session, task_id=t2.id)
        assert canceled.status == "canceled"
