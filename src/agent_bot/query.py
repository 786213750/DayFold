"""Structured task query builder."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable

from sqlalchemy import func
from sqlmodel import Session, case, col, select

from agent_bot.models import Project, Task


class QueryError(ValueError):
    pass


@dataclass
class ProjectResolution:
    ids: list[int]
    names: list[str]


def resolve_project_ids(session: Session, names: list[str]) -> ProjectResolution:
    resolved_ids: list[int] = []
    resolved_names: list[str] = []
    for name in names:
        exact = list(
            session.exec(
                select(Project).where(func.lower(Project.name) == name.lower())
            ).all()
        )
        matches = exact
        if not matches:
            matches = list(
                session.exec(
                    select(Project).where(Project.name.ilike(f"%{name}%"))
                ).all()
            )
        if len(matches) == 0:
            raise QueryError(f"unknown_project:{name}")
        if len(matches) > 1:
            candidates = [p.name for p in matches]
            raise QueryError(f"ambiguous_project:{name}:{'|'.join(candidates)}")
        resolved_ids.append(matches[0].id)
        resolved_names.append(matches[0].name)
    return ProjectResolution(ids=resolved_ids, names=resolved_names)


def apply_sort(stmt, sort: list[str]):
    ordering = []
    priority_case = case(
        (col(Task.priority) == "high", 0),
        (col(Task.priority) == "med", 1),
        (col(Task.priority) == "low", 2),
        else_=99,
    )
    for s in sort:
        key, direction = s.split()
        if key == "due_date":
            ordering.append(col(Task.due_date).asc() if direction == "asc" else col(Task.due_date).desc())
        elif key == "priority":
            ordering.append(priority_case.asc() if direction == "asc" else priority_case.desc())
        elif key == "updated_at":
            ordering.append(col(Task.updated_at).asc() if direction == "asc" else col(Task.updated_at).desc())
        elif key == "completed_at":
            ordering.append(col(Task.completed_at).asc() if direction == "asc" else col(Task.completed_at).desc())
        elif key == "id":
            ordering.append(col(Task.id).asc() if direction == "asc" else col(Task.id).desc())
    if ordering:
        stmt = stmt.order_by(*ordering)
    return stmt


def select_fields(task: Task, project_name: str | None, fields: list[str]) -> dict:
    row = {}
    for field in fields:
        if field == "id":
            row["id"] = task.id
        elif field == "title":
            row["title"] = task.title
        elif field == "status":
            row["status"] = task.status
        elif field == "project_name":
            row["project_name"] = project_name or task.project
        elif field == "due_date":
            row["due_date"] = task.due_date.isoformat() if task.due_date else None
        elif field == "priority":
            row["priority"] = task.priority
        elif field == "source_path":
            row["source_path"] = task.source_path
        elif field == "updated_at":
            row["updated_at"] = task.updated_at.isoformat() if task.updated_at else None
        elif field == "completed_at":
            row["completed_at"] = task.completed_at.isoformat() if task.completed_at else None
    return row


def build_task_query(session: Session, filters: dict):
    stmt = select(Task, Project.name).select_from(Task).join(
        Project, Project.id == Task.project_id, isouter=True
    )

    if project_filter := filters.get("project"):
        names = project_filter if isinstance(project_filter, list) else [project_filter]
        resolution = resolve_project_ids(session, names)
        stmt = stmt.where(Task.project_id.in_(resolution.ids))

    if status := filters.get("status"):
        stmt = stmt.where(Task.status.in_(status))

    if text := filters.get("text"):
        stmt = stmt.where(Task.title.ilike(f"%{text}%"))

    if due_on := filters.get("due_on"):
        stmt = stmt.where(Task.due_date == date.fromisoformat(due_on))
    if due_before := filters.get("due_before"):
        stmt = stmt.where(Task.due_date < date.fromisoformat(due_before))
    if due_after := filters.get("due_after"):
        stmt = stmt.where(Task.due_date > date.fromisoformat(due_after))

    if updated_before := filters.get("updated_before"):
        d = date.fromisoformat(updated_before)
        stmt = stmt.where(func.date(Task.updated_at) < d.isoformat())
    if updated_after := filters.get("updated_after"):
        d = date.fromisoformat(updated_after)
        stmt = stmt.where(func.date(Task.updated_at) > d.isoformat())

    if source_contains := filters.get("source_path_contains"):
        stmt = stmt.where(Task.source_path.ilike(f"%{source_contains}%"))

    if ids := filters.get("task_ids"):
        stmt = stmt.where(Task.id.in_(ids))

    if "include_null_due" in filters:
        include_null_due = filters.get("include_null_due")
        if include_null_due is False:
            stmt = stmt.where(Task.due_date.is_not(None))

    return stmt
