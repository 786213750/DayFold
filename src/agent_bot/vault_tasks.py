"""Parse checkbox tasks from markdown."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


MARKER_RE = re.compile(r"(?:<!--\s*DAYFOLD:TID=(\d+)\s*-->|%%\s*DAYFOLD:TID=(\d+)\s*%%)")
CHECKBOX_RE = re.compile(r"^\s*-\s*\[( |x|X)\]\s+(.*)$")
DUE_RE = re.compile(r"📅\s*(\d{4}-\d{2}-\d{2})")
TAG_RE = re.compile(r"(?:^|\s)#([A-Za-z0-9_-]+)")


@dataclass
class TaskCandidate:
    checked: bool
    title: str
    marker_task_id: Optional[int]
    tags: list[str]
    due_date: Optional[str]
    line_index: int
    original_line: str


def normalize_title(title: str) -> str:
    text = title.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_checkbox_tasks(markdown_text: str) -> list[TaskCandidate]:
    tasks: list[TaskCandidate] = []
    lines = markdown_text.splitlines()
    for idx, line in enumerate(lines):
        m = CHECKBOX_RE.match(line)
        if not m:
            continue
        checked = m.group(1).lower() == "x"
        rest = m.group(2)
        marker_match = MARKER_RE.search(rest)
        if marker_match:
            marker_task_id = int(marker_match.group(1) or marker_match.group(2))
        else:
            marker_task_id = None
        if marker_match:
            rest = rest.replace(marker_match.group(0), "").rstrip()
        due_match = DUE_RE.search(rest)
        due_date = due_match.group(1) if due_match else None
        tags = [t for t in TAG_RE.findall(rest)]
        title = rest.strip()
        tasks.append(
            TaskCandidate(
                checked=checked,
                title=title,
                marker_task_id=marker_task_id,
                tags=tags,
                due_date=due_date,
                line_index=idx,
                original_line=line,
            )
        )
    return tasks


def find_nearest_heading(markdown_text: str, line_index: int) -> Optional[str]:
    lines = markdown_text.splitlines()
    for i in range(line_index, -1, -1):
        line = lines[i].strip()
        if line.startswith("#"):
            return line.lstrip("#").strip() or None
    return None
