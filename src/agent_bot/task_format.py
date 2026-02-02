"""Deterministic task title formatter."""

from __future__ import annotations

import re

VERB_STARTS = {
    "go",
    "buy",
    "call",
    "email",
    "reply",
    "message",
    "send",
    "finish",
    "complete",
    "review",
    "plan",
    "draft",
    "submit",
    "clean",
    "organize",
    "research",
    "apply",
    "ask",
    "msg",
    "message",
    "practice",
    "study",
    "read",
    "write",
    "code",
    "build",
    "fix",
    "update",
    "backup",
    "pay",
    "book",
    "schedule",
    "meet",
    "prepare",
    "check",
    "run",
    "walk",
    "work",
    "train",
    "exercise",
    "snowboard",
    "sell",
    "continue",
}

VAGUE_WORDS = {
    "something",
    "stuff",
    "things",
    "thing",
    "it",
    "this",
    "that",
    "todo",
}

LEADING_PHRASES = [
    "i want to",
    "i will",
    "i'm going to",
    "im going to",
    "i need to",
    "need to",
    "i have to",
    "i gotta",
    "please",
    "can you",
    "could you",
    "let's",
    "lets",
]

COMMON_TYPO_MAP = {
    "whistlet": "Whistler",
}

COMMON_CAPITALIZATION = {
    "leetcode": "Leetcode",
}

DATE_WORDS_RE = re.compile(
    r"\b(today|tomorrow|tmr|tmrw|tonight|next\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)|this\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
    re.IGNORECASE,
)


def format_task_title(raw: str) -> tuple[str, bool, str | None]:
    if not raw or not raw.strip():
        return "", True, "What should the task be?"

    text = " ".join(raw.strip().split())
    lowered = text.lower()

    for phrase in LEADING_PHRASES:
        if lowered.startswith(phrase):
            text = text[len(phrase) :].strip()
            lowered = text.lower()
            break

    if lowered.startswith("to "):
        text = text[3:].strip()
        lowered = text.lower()

    if lowered.startswith("do "):
        remainder = text[3:].strip()
        if remainder:
            first = remainder.split()[0].lower()
            if first in VERB_STARTS:
                text = remainder
                lowered = text.lower()

    if lowered.startswith("msg "):
        text = f"Message {text[4:].strip()}"
        lowered = text.lower()

    # Expand common abbreviations
    text = re.sub(r"\btmrw?\b", "tomorrow", text, flags=re.IGNORECASE)

    # Specific pattern: "go to X to Y" -> "Go to Y at X"
    m = re.match(r"^go to (.+) to (.+)$", text, flags=re.IGNORECASE)
    if m:
        place = m.group(1).strip().title()
        activity = m.group(2).strip()
        text = f"Go to {activity} at {place}"

    # Remove date words from title to keep it short
    text = DATE_WORDS_RE.sub("", text).strip()
    text = " ".join(text.split())

    # Fix common typos
    for typo, correction in COMMON_TYPO_MAP.items():
        text = re.sub(rf"\b{re.escape(typo)}\b", correction, text, flags=re.IGNORECASE)

    # Apply common capitalization
    for word, correction in COMMON_CAPITALIZATION.items():
        text = re.sub(rf"\b{re.escape(word)}\b", correction, text, flags=re.IGNORECASE)

    if not text:
        return "", True, "What should the task be?"

    words = text.split()
    if len(words) <= 1 and words[0].lower() not in VERB_STARTS:
        return text, True, "What action should this task start with?"

    # Ensure sentence case
    text = text[0].upper() + text[1:]

    first_word = text.split()[0].lower()
    if first_word not in VERB_STARTS:
        if first_word in VAGUE_WORDS:
            return text, True, "What action should this task start with?"
        text = f"Do {text}"
        text = text[0].upper() + text[1:]

    return text, False, None
