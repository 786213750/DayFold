from __future__ import annotations

import time

from loguru import logger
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
    model = get_model()
    start = time.perf_counter()
    try:
        return client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "llm_request model={} messages={} tools={} duration_ms={:.1f}",
            model,
            len(messages),
            len(tools),
            elapsed_ms,
        )
