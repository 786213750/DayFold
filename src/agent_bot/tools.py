"""Agent tool definitions and implementations."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlmodel import case, col, select

from agent_bot.config import get_obsidian_vault_path, get_timezone
from agent_bot.db import session_scope
from agent_bot.md_edit import append_task_line, update_task_line
from agent_bot.models import Task
from agent_bot.obsidian import ensure_daily_note
from agent_bot.query import QueryError, apply_sort, build_task_query, select_fields
from agent_bot.llm import rewrite_task_title
from agent_bot.task_store import OPEN_STATUSES, complete_task, create_task
from agent_bot.vault_sync import sync_vault


class ToolError(ValueError):
    pass


def _parse_date(value: str) -> date:
    if not value or len(value) != 10:
        raise ToolError("date must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise ToolError("date must be YYYY-MM-DD") from e


def _require_priority(value: str | None) -> str:
    if value is None:
        return "med"
    if value not in {"high", "med", "low"}:
        raise ToolError("priority must be one of: high, med, low")
    return value


def create_task_tool(
    *,
    title: str,
    project: str | None = None,
    priority: str | None = None,
    due_date: str | None = None,
    date_iso: str | None = None,
    tags: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    if not title:
        raise ToolError("title is required")
    priority_value = _require_priority(priority)
    due = _parse_date(due_date) if due_date else None

    vault = get_obsidian_vault_path()
    if vault is None:
        raise ToolError("Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file.")
    if date_iso:
        target_date = _parse_date(date_iso)
    else:
        target_date = datetime.now(get_timezone()).date()
    daily_path = ensure_daily_note(target_date.isoformat())

    with session_scope() as session:
        project_value = project or "Daily Tasks"
        task = create_task(
            session,
            title=title,
            project=project_value,
            priority=priority_value,
            due_date=due,
            tags=tags,
            notes=notes,
        )
        task.source_path = str(daily_path.relative_to(vault))
        session.add(task)
        session.commit()
        session.refresh(task)

    append_task_line(daily_path, title=title, task_id=task.id, checked=task.status == "done")

    return {
        "task_id": task.id,
        "title": task.title,
        "project": task.project,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else None,
    }


def create_task_in_daily_tool(*, title: str, date_iso: str | None = None) -> dict[str, Any]:
    if not title:
        raise ToolError("title is required")
    if date_iso:
        _parse_date(date_iso)
    return create_task_tool(title=title, date_iso=date_iso)


def complete_task_tool(*, task_id: int) -> dict[str, Any]:
    vault = get_obsidian_vault_path()
    if vault is None:
        raise ToolError("Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file.")
    with session_scope() as session:
        task = session.get(Task, task_id)
        if not task:
            raise ToolError("task not found")
        if not task.source_path:
            sync_vault()
            task = session.get(Task, task_id)
            if not task or not task.source_path:
                raise ToolError("task has no source_path to update; run sync and ensure marker exists")
        update_task_line(vault / task.source_path, task_id=task_id, checked=True)
        task = complete_task(session, task_id=task_id)
    return {"task_id": task.id, "status": "done"}


def modify_task_tool(*, task_id: int, title: str) -> dict[str, Any]:
    if not title:
        raise ToolError("title is required")
    vault = get_obsidian_vault_path()
    if vault is None:
        raise ToolError("Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file.")
    with session_scope() as session:
        task = session.get(Task, task_id)
        if not task:
            raise ToolError("task not found")
        if not task.source_path:
            sync_vault()
            task = session.get(Task, task_id)
            if not task or not task.source_path:
                raise ToolError("task has no source_path to update; run sync and ensure marker exists")
        update_task_line(vault / task.source_path, task_id=task_id, title=title)
        task.title = title
        task.updated_at = datetime.now(get_timezone())
        session.add(task)
        session.commit()
        session.refresh(task)
    return {"task_id": task.id, "status": task.status, "title": task.title}


def remove_task_tool(*, task_id: int) -> dict[str, Any]:
    vault = get_obsidian_vault_path()
    if vault is None:
        raise ToolError("Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file.")
    with session_scope() as session:
        task = session.get(Task, task_id)
        if not task:
            raise ToolError("task not found")
        if not task.source_path:
            sync_vault()
            task = session.get(Task, task_id)
            if not task or not task.source_path:
                raise ToolError("task has no source_path to update; run sync and ensure marker exists")
        update_task_line(vault / task.source_path, task_id=task_id, checked=True)
        task.status = "canceled"
        task.updated_at = datetime.now(get_timezone())
        session.add(task)
        session.commit()
        session.refresh(task)
    return {"task_id": task.id, "status": task.status}


def get_current_datetime_tool() -> dict[str, Any]:
    tz = get_timezone()
    now = datetime.now(tz)
    return {
        "now_iso": now.isoformat(),
        "date": now.date().isoformat(),
        "time": now.strftime("%H:%M"),
        "timezone": str(tz),
    }


def sync_vault_tool(*, mode: str = "full", file: str | None = None) -> dict[str, Any]:
    if mode not in {"full", "incremental"}:
        raise ToolError("mode must be 'full' or 'incremental'")
    stats = sync_vault(mode="full")
    tz = get_timezone()
    now = datetime.now(tz)
    return {
        "synced_files": stats.files_scanned,
        "updated_tasks": stats.tasks_updated,
        "created_tasks": stats.tasks_created,
        "warnings": stats.warnings,
        "completed_at": now.isoformat(),
    }


def _format_task_line_brief(task) -> str:
    due = task.due_date.isoformat() if task.due_date else None
    due_part = f", due {due}" if due else ""
    return f"- [ ] ({task.id}) {task.title} ({task.priority}{due_part})"


def get_brief_tool(*, date_iso: str, is_today: bool) -> dict[str, Any]:
    target_date = _parse_date(date_iso)
    tz = get_timezone()

    with session_scope() as session:
        overdue = []
        due_today = []
        if is_today:
            overdue = list(
                session.exec(
                    select(Task)
                    .where(Task.status.in_(OPEN_STATUSES))
                    .where(Task.due_date.is_not(None))
                    .where(Task.due_date < target_date)
                ).all()
            )
        due_today = list(
            session.exec(
                select(Task)
                .where(Task.status.in_(OPEN_STATUSES))
                .where(Task.due_date == target_date)
            ).all()
        )

        tasks = due_today
        if len(tasks) < 5:
            needed = 5 - len(tasks)
            priority_case = case(
                (col(Task.priority) == "high", 0),
                (col(Task.priority) == "med", 1),
                (col(Task.priority) == "low", 2),
                else_=99,
            )
            undated = list(
                session.exec(
                    select(Task)
                    .where(Task.status.in_(OPEN_STATUSES))
                    .where(Task.due_date.is_(None))
                    .order_by(priority_case, col(Task.updated_at).desc())
                    .limit(needed)
                ).all()
            )
            tasks.extend(undated)

    priority_rank = {"high": 0, "med": 1, "low": 2}

    def task_sort_key(t):
        return (priority_rank.get(t.priority, 99), t.due_date or date.max, -t.updated_at.timestamp())

    overdue_sorted = sorted(overdue, key=task_sort_key)
    tasks_sorted = sorted(tasks, key=task_sort_key)
    top_tasks = tasks_sorted

    task_lines = [_format_task_line_brief(t) for t in top_tasks] or ["- (none)"]

    lines = [
        f"Dayfold Brief — {target_date.isoformat()} ({tz})",
        "",
        "Top tasks",
        *task_lines,
    ]

    if is_today and overdue_sorted:
        lines.extend(["", "Overdue", *[_format_task_line_brief(t) for t in overdue_sorted]])

    summary = "\n".join(lines)
    return {"summary": summary}


def query_tasks_tool(
    *,
    filters: dict | None = None,
    fields: list[str] | None = None,
    sort: list[str] | None = None,
    limit: int | None = None,
    offset: int | None = None,
) -> dict[str, Any]:
    if filters is None:
        filters = {}

    for key in ["due_on", "due_before", "due_after", "updated_before", "updated_after"]:
        if key in filters and filters[key]:
            _parse_date(filters[key])

    allowed_fields = {
        "id",
        "title",
        "status",
        "project_name",
        "due_date",
        "priority",
        "source_path",
        "updated_at",
        "completed_at",
        "tags",
        "notes",
    }
    allowed_sort = {
        "due_date asc",
        "due_date desc",
        "priority asc",
        "priority desc",
        "updated_at asc",
        "updated_at desc",
        "completed_at asc",
        "completed_at desc",
        "title asc",
        "title desc",
        "status asc",
        "status desc",
        "project_name asc",
        "project_name desc",
        "id asc",
        "id desc",
    }

    default_fields = ["id", "title", "status", "project_name", "due_date", "priority"]
    default_sort = ["due_date asc", "priority desc", "updated_at desc"]
    fields = fields or default_fields
    sort = sort or default_sort

    field_alias = {
        "project": "project_name",
        "task_id": "id",
        "completed": "completed_at",
        "completed_date": "completed_at",
        "done": "completed_at",
        "date_iso": "due_date",
    }
    normalized_fields = [field_alias.get(str(f).strip(), f) for f in fields]
    fields = normalized_fields

    normalized_sort = []
    alias_sort = {
        "completed": "completed_at",
        "completed_date": "completed_at",
        "done": "completed_at",
        "project": "project_name",
        "date_iso": "due_date",
    }
    for s in sort:
        s_norm = str(s).strip().lower().replace(":", " ")
        if s_norm.endswith("_asc") or s_norm.endswith("_desc"):
            if s_norm.endswith("_asc"):
                field = s_norm[: -len("_asc")]
                direction = "asc"
            else:
                field = s_norm[: -len("_desc")]
                direction = "desc"
            s_norm = f"{field} {direction}"
        s_norm = " ".join(s_norm.split())
        if s_norm in alias_sort:
            s_norm = alias_sort[s_norm]
        if s_norm in {"due_date", "priority", "updated_at", "completed_at", "id"}:
            s_norm = f"{s_norm} asc"
        if s_norm in {"project_name", "title", "status"}:
            s_norm = f"{s_norm} asc"
        normalized_sort.append(s_norm)
    sort = normalized_sort

    if any(f not in allowed_fields for f in fields):
        fields = [f for f in fields if f in allowed_fields]
        if not fields:
            fields = default_fields
    if any(s not in allowed_sort for s in sort):
        raise ToolError("invalid sort requested")
    limit = min(limit or 50, 200)
    offset = offset or 0

    try:
        with session_scope() as session:
            stmt = build_task_query(session, filters)
            stmt = apply_sort(stmt, sort)
            rows = session.exec(stmt.limit(limit).offset(offset)).all()
            result_rows = []
            for task, project_name in rows:
                result_rows.append(select_fields(task, project_name, fields))
    except QueryError as e:
        msg = str(e)
        if msg.startswith("ambiguous_project:"):
            parts = msg.split(":", 2)
            candidates = parts[2].split("|") if len(parts) > 2 else []
            return {"error": "ambiguous_project", "candidates": candidates}
        if msg.startswith("unknown_project:"):
            parts = msg.split(":", 1)
            return {"error": "unknown_project", "message": parts[1]}
        raise ToolError(msg) from e

    return {
        "returned": len(result_rows),
        "limit": limit,
        "offset": offset,
        "rows": result_rows,
    }


def ensure_daily_note_tool(*, date_iso: str) -> dict[str, Any]:
    _parse_date(date_iso)
    path = ensure_daily_note(date_iso)
    vault = get_obsidian_vault_path()
    if vault is None:
        raise ToolError("Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file.")
    return {"relative_path": str(path.relative_to(vault))}


def rewrite_task_title_tool(*, title: str) -> dict[str, Any]:
    return rewrite_task_title(title)


def project_stats_tool(*, project: str, date_iso: str, is_today: bool) -> dict[str, Any]:
    target_date = _parse_date(date_iso)
    try:
        with session_scope() as session:
            from agent_bot.query import resolve_project_ids

            resolution = resolve_project_ids(session, [project])
            pid = resolution.ids[0]
            base = select(Task).where(Task.project_id == pid)
            todo_count = len(session.exec(base.where(Task.status == "todo")).all())
            done_count = len(session.exec(base.where(Task.status == "done")).all())
            canceled_count = len(session.exec(base.where(Task.status == "canceled")).all())
            due_today_count = len(
                session.exec(base.where(Task.status == "todo").where(Task.due_date == target_date)).all()
            )
            overdue_count = 0
            if is_today:
                overdue_count = len(
                    session.exec(
                        base.where(Task.status == "todo").where(Task.due_date < target_date)
                    ).all()
                )
            completed_last_7d = len(
                session.exec(
                    base.where(Task.completed_at.is_not(None)).where(
                        Task.completed_at >= datetime.now(get_timezone()) - timedelta(days=7)
                    )
                ).all()
            )
    except QueryError as e:
        msg = str(e)
        if msg.startswith("ambiguous_project:"):
            parts = msg.split(":", 2)
            candidates = parts[2].split("|") if len(parts) > 2 else []
            return {"error": "ambiguous_project", "candidates": candidates}
        if msg.startswith("unknown_project:"):
            parts = msg.split(":", 1)
            return {"error": "unknown_project", "message": parts[1]}
        raise ToolError(msg) from e

    return {
        "project": resolution.names[0],
        "todo_count": todo_count,
        "done_count": done_count,
        "canceled_count": canceled_count,
        "due_today_count": due_today_count,
        "overdue_count": overdue_count if is_today else None,
        "completed_last_7d": completed_last_7d,
    }


TOOL_DEFS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "Create a task in the DB.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "project": {"type": "string"},
                    "priority": {"type": "string", "enum": ["high", "med", "low"]},
                    "due_date": {"type": "string"},
                    "date_iso": {"type": "string"},
                    "tags": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": "Mark a task as done by ID.",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "integer"}},
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "modify_task",
            "description": "Modify a task title by ID.",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "integer"}, "title": {"type": "string"}},
                "required": ["task_id", "title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remove_task",
            "description": "Remove a task (mark canceled) by ID.",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "integer"}},
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_datetime",
            "description": "Get the current local date and time (America/Vancouver).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_brief",
            "description": "Get a brief for a specific date without writing to Obsidian.",
            "parameters": {
                "type": "object",
                "properties": {"date_iso": {"type": "string"}, "is_today": {"type": "boolean"}},
                "required": ["date_iso", "is_today"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sync_vault",
            "description": "Sync Obsidian vault tasks into the DB.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "enum": ["full"]},
                    "file": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_task_in_daily",
            "description": "Create a task and append it to a daily note (no headers).",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "date_iso": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ensure_daily_note",
            "description": "Ensure a daily note file exists for a given date (YYYY-MM-DD).",
            "parameters": {
                "type": "object",
                "properties": {"date_iso": {"type": "string"}},
                "required": ["date_iso"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rewrite_task_title",
            "description": "Rewrite and normalize a task title to start with a verb.",
            "parameters": {
                "type": "object",
                "properties": {"title": {"type": "string"}},
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_tasks",
            "description": "Query tasks with structured filters and fields.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filters": {"type": "object"},
                    "fields": {"type": "array", "items": {"type": "string"}},
                    "sort": {"type": "array", "items": {"type": "string"}},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                    "offset": {"type": "integer", "minimum": 0},
                },
                "required": ["filters"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "project_stats",
            "description": "Get aggregate stats for a project.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project": {"type": "string"},
                    "date_iso": {"type": "string"},
                    "is_today": {"type": "boolean"},
                },
                "required": ["project", "date_iso", "is_today"],
            },
        },
    },
]


TOOL_IMPLS = {
    "create_task": create_task_tool,
    "create_task_in_daily": create_task_in_daily_tool,
    "complete_task": complete_task_tool,
    "modify_task": modify_task_tool,
    "remove_task": remove_task_tool,
    "get_current_datetime": get_current_datetime_tool,
    "get_brief": get_brief_tool,
    "sync_vault": sync_vault_tool,
    "ensure_daily_note": ensure_daily_note_tool,
    "rewrite_task_title": rewrite_task_title_tool,
    "query_tasks": query_tasks_tool,
    "project_stats": project_stats_tool,
}
