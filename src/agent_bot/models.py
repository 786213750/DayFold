"""SQLModel data models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from agent_bot.config import get_timezone


def now_local() -> datetime:
    return datetime.now(get_timezone())


class Project(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    created_at: datetime = Field(default_factory=now_local, index=True)
    updated_at: datetime = Field(default_factory=now_local, index=True)


class Task(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    project: str
    project_id: Optional[int] = Field(default=None, index=True, foreign_key="project.id")
    status: str = Field(default="todo", index=True)
    priority: str = Field(default="med", index=True)
    due_date: Optional[date] = Field(default=None, index=True)
    tags: Optional[str] = None
    notes: Optional[str] = None
    source_path: Optional[str] = Field(default=None, index=True)
    source_heading: Optional[str] = None
    archived: bool = Field(default=False, index=True)
    completed_at: Optional[datetime] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=now_local, index=True)
    updated_at: datetime = Field(default_factory=now_local, index=True)
