"""API chat smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

import agent_bot.api as api
from agent_bot.api import app


def test_api_chat_smoke(monkeypatch):
    def fake_run_agent(session_id: str, message: str) -> str:
        return "ok"

    monkeypatch.setattr(api, "run_agent", fake_run_agent)
    client = TestClient(app)
    response = client.post("/chat", json={"session_id": "s1", "message": "hello"})
    assert response.status_code == 200
    assert response.json()["reply"] == "ok"
