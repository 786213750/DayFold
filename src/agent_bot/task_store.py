"""Task CRUD and matching helpers."""

from __future__ import annotations

from datetime import date
from typing import Optional

from difflib import SequenceMatcher
from sqlmodel import Session, and_, case, col, or_, select

from agent_bot.models import Project, Task, now_local
from agent_bot.vault_tasks import normalize_title

OPEN_STATUSES = {"todo", "doing", "blocked"}

PRIORITY_ORDER = {"high": 0, "med": 1, "low": 2}


def create_task(
    session: Session,
    *,
    title: str,
    project: str,
    priority: str = "med",
    due_date: Optional[date] = None,
    tags: Optional[str] = None,
    notes: Optional[str] = None,
) -> Task:
    project_id = None
    if project:
        project_id = get_or_create_project_id(session, project)
    task = Task(
        title=title,
        project=project,
        project_id=project_id,
        priority=priority,
        due_date=due_date,
        tags=tags,
        notes=notes,
        created_at=now_local(),
        updated_at=now_local(),
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def complete_task(session: Session, *, task_id: int) -> Task:
    task = session.get(Task, task_id)
    if not task:
        raise ValueError(f"Task {task_id} not found")
    task.status = "done"
    task.completed_at = now_local()
    task.updated_at = now_local()
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def cancel_task(session: Session, *, task_id: int) -> Task:
    task = session.get(Task, task_id)
    if not task:
        raise ValueError(f"Task {task_id} not found")
    task.status = "canceled"
    task.completed_at = None
    task.updated_at = now_local()
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def list_open_tasks_for_today_brief(session: Session, *, limit: int = 5) -> list[Task]:
    priority_case = case(
        (col(Task.priority) == "high", 0),
        (col(Task.priority) == "med", 1),
        (col(Task.priority) == "low", 2),
        else_=99,
    )
    due_nulls_last = case((col(Task.due_date).is_(None), 1), else_=0)

    stmt = (
        select(Task)
        .where(and_(Task.status.in_(OPEN_STATUSES)))
        .order_by(priority_case, due_nulls_last, col(Task.due_date), col(Task.created_at))
        .limit(limit)
    )
    return list(session.exec(stmt).all())


def get_last_used_project(session: Session) -> str | None:
    stmt = select(Task.project).order_by(col(Task.created_at).desc()).limit(1)
    row = session.exec(stmt).first()
    return row if row else None


def get_or_create_project_id(session: Session, project_name: str) -> int:
    existing = session.exec(
        select(Project).where(Project.name == project_name)
    ).first()
    if existing:
        return existing.id
    project = Project(name=project_name, created_at=now_local(), updated_at=now_local())
    session.add(project)
    session.commit()
    session.refresh(project)
    return project.id


def find_best_match_for_candidate(
    session: Session, *, title_norm: str, context_path: str | None, limit: int = 20
) -> tuple[int | None, float]:
    stmt = (
        select(Task)
        .where(or_(Task.archived == False, Task.archived.is_(None)))  # noqa: E712
        .where(Task.status != "canceled")
        .order_by(col(Task.updated_at).desc())
        .limit(limit)
    )
    tasks = list(session.exec(stmt).all())
    best_id = None
    best_score = 0.0
    for task in tasks:
        task_norm = normalize_title(task.title)
        score = SequenceMatcher(None, title_norm, task_norm).ratio()
        if context_path and task.source_path and context_path == task.source_path:
            score = min(1.0, score + 0.03)
        if score > best_score:
            best_score = score
            best_id = task.id
    if best_score >= 0.92:
        return best_id, best_score
    return None, best_score
