"""Agent loop and system prompt."""

from __future__ import annotations

import json
from collections import deque
from typing import Deque

from loguru import logger

from agent_bot.llm import chat_completion
from agent_bot.tools import TOOL_DEFS, TOOL_IMPLS, ToolError


SYSTEM_PROMPT = (
    "You are Dayfold, a personal assistant for tasks only. "
    "You MUST use tools to create/modify/complete/remove tasks. "
    "Before any task action or brief, call sync_vault (full) exactly once. "
    "When the user uses relative dates (today, tomorrow, next monday), "
    "call get_current_datetime first, then compute an ISO date (YYYY-MM-DD). "
    "For briefs/top tasks on any date, first call sync_vault (full), "
    "then call get_current_datetime, then call get_brief(date_iso, is_today). "
    "For add-task with a relative or explicit date, call get_current_datetime (for relative), "
    "compute date_iso, then call ensure_daily_note(date_iso), then create_task with date_iso. "
    "If the user says 'I want to ...' or similar personal intent, treat it as add-task. "
    "For add-task, use create_task_in_daily (not query_tasks). "
    "Before creating any task, call rewrite_task_title with the raw title. "
    "If it returns needs_clarification=true, ask the question and stop. "
    "Otherwise use the formatted title for create_task_in_daily. "
    "Do not invent project, notes, or due_date unless explicitly provided. "
    "Weekday rules: 'monday' means the upcoming Monday including today if today is Monday; "
    "'next monday' means the Monday of next week (strictly after the upcoming Monday if today is Monday). "
    "Example: if today is Sunday 2026-02-01, next Monday is 2026-02-02. "
    "For task lists or searches, call query_tasks with structured filters. "
    "For project stats, call get_current_datetime then project_stats(project, date_iso, is_today). "
    "If sync_vault fails, return an error that the DB may be stale. "
    "For explicit YYYY-MM-DD, you may still call get_current_datetime to decide is_today. "
    "If you cannot compute a confident date, ask for an explicit YYYY-MM-DD. "
    "Ask clarifying questions if required fields are missing. "
    "Use modify_task to change titles and remove_task to cancel."
)

MAX_TOOL_LOOPS = 12
MEMORY_LIMIT = 30
_SESSIONS: dict[str, Deque[dict]] = {}


def _get_memory(session_id: str) -> Deque[dict]:
    if session_id not in _SESSIONS:
        _SESSIONS[session_id] = deque(maxlen=MEMORY_LIMIT)
    return _SESSIONS[session_id]


def run_agent(session_id: str, message: str) -> str:
    memory = _get_memory(session_id)
    memory.append({"role": "user", "content": message})

    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *list(memory)]
    sync_cache = None
    sync_called = False

    for _ in range(MAX_TOOL_LOOPS):
        response = chat_completion(messages, TOOL_DEFS)
        msg = response.choices[0].message
        logger.debug("assistant content={} tool_calls={}", msg.content, bool(msg.tool_calls))

        if msg.tool_calls:
            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )

            for tc in msg.tool_calls:
                tool_name = tc.function.name
                if tool_name not in TOOL_IMPLS:
                    return f"Tool error: unknown tool '{tool_name}'"
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError as e:
                    return f"Tool error: invalid JSON arguments for {tool_name}: {e}"
                logger.info("tool_call name={} args={}", tool_name, args)
                try:
                    if tool_name == "sync_vault":
                        if sync_cache is None:
                            result = TOOL_IMPLS[tool_name](**args)
                            sync_cache = result
                            sync_called = True
                        else:
                            result = dict(sync_cache)
                            result["already_synced"] = True
                            sync_called = True
                    else:
                        result = TOOL_IMPLS[tool_name](**args)
                except ToolError as e:
                    return f"Tool error: {e}"
                except Exception as e:  # noqa: BLE001
                    return f"Tool error: {type(e).__name__}: {e}"

                logger.info("tool_result name={} result={}", tool_name, result)
                if tool_name == "rewrite_task_title" and result.get("needs_clarification"):
                    question = result.get("question") or "What action should this task start with?"
                    memory.append({"role": "assistant", "content": question})
                    return question
                tool_msg = {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                }
                messages.append(tool_msg)
                if tool_name == "sync_vault" and result.get("already_synced"):
                    messages.append(
                        {
                            "role": "system",
                            "content": "Sync already completed for this request. Do not call sync_vault again.",
                        }
                    )
            continue

        content = (msg.content or "").strip()
        if content:
            memory.append({"role": "assistant", "content": content})
        return content or "Sorry, I couldn't complete that."

    return "Sorry, I couldn't complete that due to too many tool calls."
"""Agent loop and system prompt."""
