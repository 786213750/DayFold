"""Tests agent date resolution flow."""

from __future__ import annotations

import json

import agent_bot.agent as agent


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


def test_agent_date_flow(monkeypatch):
    calls = []

    def fake_sync_vault(mode: str = "full", file: str | None = None):
        calls.append(("sync_vault", mode, file))
        return {"synced_files": 1, "updated_tasks": 0, "created_tasks": 0, "warnings": [], "completed_at": "2026-01-30T10:00:00-08:00"}

    def fake_get_current_datetime():
        calls.append("get_current_datetime")
        return {
            "now_iso": "2026-01-30T10:00:00-08:00",
            "date": "2026-01-30",
            "time": "10:00",
            "timezone": "America/Vancouver",
        }

    def fake_get_brief(date_iso: str, is_today: bool):
        calls.append(("get_brief", date_iso, is_today))
        return {"summary": f"Brief for {date_iso} today={is_today}"}

    monkeypatch.setattr(
        agent,
        "TOOL_IMPLS",
        {
            "sync_vault": fake_sync_vault,
            "get_current_datetime": fake_get_current_datetime,
            "get_brief": fake_get_brief,
        },
    )

    responses = [
        FakeResponse(
            FakeMessage(
                content=None,
                tool_calls=[FakeToolCall("1", "sync_vault", {"mode": "full"})],
            )
        ),
        FakeResponse(
            FakeMessage(
                content=None,
                tool_calls=[FakeToolCall("2", "get_current_datetime", {})],
            )
        ),
        FakeResponse(
            FakeMessage(
                content=None,
                tool_calls=[FakeToolCall("3", "get_brief", {"date_iso": "2026-01-31", "is_today": False})],
            )
        ),
        FakeResponse(FakeMessage(content="Here is your brief.")),
    ]

    def fake_chat_completion(messages, tools):
        return responses.pop(0)

    monkeypatch.setattr(agent, "chat_completion", fake_chat_completion)

    reply = agent.run_agent("s1", "brief tomorrow")
    assert reply == "Here is your brief."
    assert calls[0][0] == "sync_vault"
    assert calls[1] == "get_current_datetime"
    assert calls[2] == ("get_brief", "2026-01-31", False)


def test_agent_query_tasks_flow(monkeypatch):
    calls = []

    def fake_sync_vault(mode: str = "full", file: str | None = None):
        calls.append(("sync_vault", mode, file))
        return {"synced_files": 1, "updated_tasks": 0, "created_tasks": 0, "warnings": [], "completed_at": "2026-01-30T10:00:00-08:00"}

    def fake_query_tasks(filters, fields=None, sort=None, limit=None, offset=None):
        calls.append(("query_tasks", filters))
        return {"returned": 1, "limit": 50, "offset": 0, "rows": [{"id": 1, "title": "Task"}]}

    monkeypatch.setattr(agent, "TOOL_IMPLS", {"sync_vault": fake_sync_vault, "query_tasks": fake_query_tasks})

    responses = [
        FakeResponse(
            FakeMessage(
                content=None,
                tool_calls=[FakeToolCall("1", "sync_vault", {"mode": "full"})],
            )
        ),
        FakeResponse(
            FakeMessage(
                content=None,
                tool_calls=[FakeToolCall("2", "query_tasks", {"filters": {"status": ["done"]}})],
            )
        ),
        FakeResponse(FakeMessage(content="Here are your tasks.")),
    ]

    def fake_chat_completion(messages, tools):
        return responses.pop(0)

    monkeypatch.setattr(agent, "chat_completion", fake_chat_completion)
    reply = agent.run_agent("s2", "show done tasks")
    assert reply == "Here are your tasks."
    assert calls[0][0] == "sync_vault"
    assert calls[1][0] == "query_tasks"
