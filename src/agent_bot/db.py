"""Database engine and session helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlmodel import SQLModel, Session, create_engine

from agent_bot.config import get_db_path

_ENGINE = None
_ENGINE_DB_PATH = None


def get_engine():
    global _ENGINE, _ENGINE_DB_PATH
    db_path = str(get_db_path())
    if _ENGINE is None or _ENGINE_DB_PATH != db_path:
        _ENGINE = create_engine(f"sqlite:///{db_path}", echo=False)
        _ENGINE_DB_PATH = db_path
    return _ENGINE


def init_db() -> None:
    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    _ensure_task_columns(engine)
    _ensure_project_table(engine)
    _drop_event_table(engine)


def _ensure_task_columns(engine) -> None:
    with engine.connect() as conn:
        rows = conn.exec_driver_sql("PRAGMA table_info(task)").fetchall()
        existing = {row[1] for row in rows}
        if "source_path" not in existing:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN source_path TEXT")
        if "source_heading" not in existing:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN source_heading TEXT")
        if "archived" not in existing:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN archived INTEGER DEFAULT 0")
        if "project_id" not in existing:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN project_id INTEGER")
        if "completed_at" not in existing:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN completed_at TEXT")


def _drop_event_table(engine) -> None:
    with engine.connect() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS event")


def _ensure_project_table(engine) -> None:
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS project ("
            "id INTEGER PRIMARY KEY,"
            "name TEXT UNIQUE,"
            "created_at TEXT,"
            "updated_at TEXT"
            ")"
        )


@contextmanager
def session_scope() -> Iterator[Session]:
    init_db()
    with Session(get_engine()) as session:
        yield session
