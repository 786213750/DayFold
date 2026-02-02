"""Tests agent task creation in daily notes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import agent_bot.agent as agent
from agent_bot.db import session_scope
from agent_bot.models import Task
from agent_bot.tools import create_task_in_daily_tool, ensure_daily_note_tool
from sqlmodel import select


class FakeFunction:
    def __init__(self, name: str, arguments: str):
        self.name = name
        self.arguments = arguments


class FakeToolCall:
    def __init__(self, tool_id: str, name: str, arguments: dict):
        self.id = tool_id
        self.function = FakeFunction(name, json.dumps(arguments))


class FakeMessage:
    def __init__(self, content: str | None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []


class FakeChoice:
    def __init__(self, message: FakeMessage):
        self.message = message


class FakeResponse:
    def __init__(self, message: FakeMessage):
        self.choices = [FakeChoice(message)]


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    vault = tmp_path / "vault"
    vault.mkdir()
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(vault))
    monkeypatch.setenv("DAILY_DIR", "Daily")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))
    monkeypatch.setenv("TIMEZONE", "America/Vancouver")
    return vault


def test_agent_add_task_next_monday(env: Path, monkeypatch: pytest.MonkeyPatch):
    calls = []

    def fake_sync_vault(mode: str = "full", file: str | None = None):
        calls.append(("sync_vault", mode))
        return {"synced_files": 1, "updated_tasks": 0, "created_tasks": 0, "warnings": [], "completed_at": "2026-01-31T10:00:00-08:00"}

    def fake_get_current_datetime():
        calls.append("get_current_datetime")
        return {
            "now_iso": "2026-01-31T10:00:00-08:00",
            "date": "2026-01-31",
            "time": "10:00",
            "timezone": "America/Vancouver",
        }

    def fake_rewrite_task_title(title: str):
        calls.append(("rewrite_task_title", title))
        return {"title": "Do Leetcode 3 sum", "needs_clarification": False, "question": None}

    monkeypatch.setattr(
        agent,
        "TOOL_IMPLS",
        {
            "sync_vault": fake_sync_vault,
            "get_current_datetime": fake_get_current_datetime,
            "ensure_daily_note": ensure_daily_note_tool,
            "rewrite_task_title": fake_rewrite_task_title,
            "create_task_in_daily": create_task_in_daily_tool,
        },
    )

    responses = [
        FakeResponse(FakeMessage(content=None, tool_calls=[FakeToolCall("1", "sync_vault", {"mode": "full"})])),
        FakeResponse(FakeMessage(content=None, tool_calls=[FakeToolCall("2", "get_current_datetime", {})])),
        FakeResponse(FakeMessage(content=None, tool_calls=[FakeToolCall("3", "rewrite_task_title", {"title": "leetcode 3 sum"})])),
        FakeResponse(FakeMessage(content=None, tool_calls=[FakeToolCall("4", "ensure_daily_note", {"date_iso": "2026-02-02"})])),
        FakeResponse(
            FakeMessage(
                content=None,
                tool_calls=[
                    FakeToolCall(
                        "5",
                        "create_task_in_daily",
                        {"title": "Do Leetcode 3 sum", "date_iso": "2026-02-02"},
                    )
                ],
            )
        ),
        FakeResponse(FakeMessage(content="Added.")),
    ]

    def fake_chat_completion(messages, tools):
        return responses.pop(0)

    monkeypatch.setattr(agent, "chat_completion", fake_chat_completion)

    reply = agent.run_agent("s1", "I want to do leetcode 3 sum next monday")
    assert reply == "Added."

    daily_path = env / "Daily" / "2026-02-02.md"
    text = daily_path.read_text(encoding="utf-8")
    assert "Do Leetcode 3 sum" in text
    assert "DAYFOLD:TID=" in text

    with session_scope() as session:
        task = session.exec(select(Task).where(Task.title == "Do Leetcode 3 sum")).first()
        assert task is not None
