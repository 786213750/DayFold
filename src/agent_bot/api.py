"""FastAPI chat endpoint."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from agent_bot.agent import run_agent


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    reply: str


app = FastAPI()


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    reply = run_agent(request.session_id, request.message)
    return ChatResponse(reply=reply)
"""FastAPI chat endpoint."""
