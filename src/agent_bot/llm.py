from __future__ import annotations

from openai import OpenAI

from agent_bot.config import get_model, require_openai_api_key

_CLIENT: OpenAI | None = None


def get_client() -> OpenAI:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = OpenAI(api_key=require_openai_api_key())
    return _CLIENT


def chat_completion(messages: list[dict], tools: list[dict]):
    client = get_client()
    return client.chat.completions.create(
        model=get_model(),
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )

