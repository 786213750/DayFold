"""OpenAI client helpers and title rewrite."""

from __future__ import annotations

import json
import time

from loguru import logger
from openai import OpenAI, OpenAIError

from agent_bot.config import get_model, require_openai_api_key
from agent_bot.task_format import VERB_STARTS, format_task_title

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
            "llm_request model={} messages={} duration_ms={:.1f}",
            model,
            len(messages),
            elapsed_ms,
        )


def rewrite_task_title(raw: str) -> dict[str, str | bool | None]:
    client = get_client()
    model = get_model()
    system = (
        "You rewrite task titles for a personal TODO list. Return ONLY strict JSON: "
        '{"title":"...", "needs_clarification":true|false, "question":"... or null"}. '
        "Rules (strict): "
        "1) The title MUST start with a base-form verb. "
        "2) If the input already starts with a verb, DO NOT add another verb like 'Do'. "
        "3) Keep it short (2-8 words) and action-oriented. "
        "4) Preserve proper nouns (people, companies). "
        "5) Strip metadata: dates, emojis, checkboxes, refs, arrows, and status words like 'nope'. "
        "6) If the input already matches the style, return it unchanged. "
        "Clarification: if action/target is missing or ambiguous, set needs_clarification=true and ask one short question. "
        "If input is a calculation/log with no clear action, ask what action is intended. "
        "Examples: "
        'Input: "I will go to whistlet to snowboard tmr" '
        'Output: {"title":"Go to snowboard at Whistler","needs_clarification":false,"question":null}. '
        'Input: "Ask [Prabhjit Thind] for referral for RBC ✅ 2026-01-28" '
        'Output: {"title":"Ask Prabhjit Thind for referral (RBC)","needs_clarification":false,"question":null}. '
        'Input: "RRSP 23,639.00 - 2500 = 21139 - 5000 = 16139 from WS -> Sell ZMMK" '
        'Output: {"title":"Sell ZMMK from WS","needs_clarification":false,"question":null}. '
        'Input: "Continue [[Coding plan]]" '
        'Output: {"title":"Continue Coding plan","needs_clarification":false,"question":null}.'
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": raw},
    ]
    start = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
        )
    except OpenAIError:  # surface API failures instead of hiding them
        logger.exception("llm_rewrite request failed")
        raise
    except Exception:  # noqa: BLE001
        logger.exception("llm_rewrite unexpected error")
        raise
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "llm_rewrite model={} duration_ms={:.1f}",
            model,
            elapsed_ms,
        )

    content = response.choices[0].message.content or ""
    try:
        parsed = _parse_json_object(content)
        if not isinstance(parsed, dict):
            raise ValueError("invalid JSON")
        title = parsed.get("title")
        needs_clarification = parsed.get("needs_clarification")
        question = parsed.get("question")
        if not isinstance(title, str):
            raise ValueError("invalid title")
        if not isinstance(needs_clarification, bool):
            raise ValueError("invalid needs_clarification")
        if question is not None and not isinstance(question, str):
            raise ValueError("invalid question")
        title = title.strip()
        title = _normalize_leading_msg(title)
        title = _strip_leading_do_if_verb(title)
        if not title:
            raise ValueError("empty title")
        return {
            "title": title,
            "needs_clarification": needs_clarification,
            "question": question,
        }
    except Exception as e:  # noqa: BLE001
        logger.warning("llm_rewrite parse failed; falling back: {} ({})", type(e).__name__, e)
        title, needs_clarification, question = format_task_title(raw)
        return {
            "title": title,
            "needs_clarification": needs_clarification,
            "question": question,
        }


def _parse_json_object(text: str) -> dict | None:
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except Exception:  # noqa: BLE001
        pass
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(stripped[start : end + 1])
    except Exception:  # noqa: BLE001
        return None


def _strip_leading_do_if_verb(title: str) -> str:
    lowered = title.lower()
    if not lowered.startswith("do "):
        return title
    remainder = title[3:].strip()
    if not remainder:
        return title
    first = remainder.split()[0].lower()
    if first in VERB_STARTS:
        return remainder[0].upper() + remainder[1:]
    return title


def _normalize_leading_msg(title: str) -> str:
    lowered = title.lower()
    if lowered.startswith("msg "):
        remainder = title[4:].strip()
        if remainder:
            return f"Message {remainder}"
    return title
