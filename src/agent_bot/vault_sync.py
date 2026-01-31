from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from sqlmodel import select

from agent_bot.config import get_obsidian_vault_path
from agent_bot.db import session_scope
from agent_bot.md_edit import upsert_task_id_marker
from agent_bot.models import Task, now_local
from agent_bot.task_store import find_best_match_for_candidate, get_or_create_project_id
from agent_bot.vault_tasks import (
    TaskCandidate,
    find_nearest_heading,
    normalize_title,
    parse_checkbox_tasks,
)


@dataclass
class SyncStats:
    files_scanned: int = 0
    tasks_seen: int = 0
    tasks_created: int = 0
    tasks_matched: int = 0
    tasks_updated: int = 0
    markers_written: int = 0
    errors: int = 0
    warnings: list[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


def _iter_markdown_files(vault: Path) -> Iterable[Path]:
    for path in vault.rglob("*.md"):
        if ".obsidian" in path.parts:
            continue
        yield path


def _derive_project(heading: str | None) -> str:
    return heading or "Daily Tasks"


def _upsert_task_with_id(
    session, *, task_id: int, title: str, status: str, project: str, source_path: str, source_heading: str | None
) -> Task:
    task = session.get(Task, task_id)
    project_id = get_or_create_project_id(session, project)
    if task is None:
        task = Task(
            id=task_id,
            title=title,
            project=project,
            project_id=project_id,
            status=status,
            priority="med",
            created_at=now_local(),
            updated_at=now_local(),
            source_path=source_path,
            source_heading=source_heading,
        )
        session.add(task)
        session.commit()
        session.refresh(task)
        return task

    task.title = title
    task.status = status
    if status == "done" and not task.completed_at:
        task.completed_at = now_local()
    if status != "done":
        task.completed_at = None
    task.project = project
    task.project_id = project_id
    task.source_path = source_path
    task.source_heading = source_heading
    task.updated_at = now_local()
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def sync_vault(file_rel_path: str | None = None) -> SyncStats:
    vault = get_obsidian_vault_path()
    if vault is None:
        raise RuntimeError("Missing OBSIDIAN_VAULT_PATH. Set it in your environment or .env file.")

    files = []
    if file_rel_path:
        files = [vault / file_rel_path]
    else:
        files = list(_iter_markdown_files(vault))

    stats = SyncStats()
    seen_ids: set[int] = set()
    for path in files:
        if ".obsidian" in path.parts:
            continue
        if not path.exists():
            continue
        stats.files_scanned += 1
        text = path.read_text(encoding="utf-8")
        candidates = parse_checkbox_tasks(text)
        if not candidates:
            continue

        rel_path = str(path.relative_to(vault))
        for cand in candidates:
            stats.tasks_seen += 1
            heading = find_nearest_heading(text, cand.line_index)
            status = "done" if cand.checked else "todo"
            project = _derive_project(heading)

            with session_scope() as session:
                if cand.marker_task_id:
                    _upsert_task_with_id(
                        session,
                        task_id=cand.marker_task_id,
                        title=cand.title,
                        status=status,
                        project=project,
                        source_path=rel_path,
                        source_heading=heading,
                    )
                    if status == "done":
                        task = session.get(Task, cand.marker_task_id)
                        if task and not task.completed_at:
                            task.completed_at = now_local()
                            session.add(task)
                            session.commit()
                    stats.tasks_updated += 1
                    seen_ids.add(cand.marker_task_id)
                    continue

                title_norm = normalize_title(cand.title)
                match_id, _score = find_best_match_for_candidate(
                    session, title_norm=title_norm, context_path=rel_path
                )

                if match_id is None:
                    task = Task(
                        title=cand.title,
                        project=project,
                        project_id=get_or_create_project_id(session, project),
                        status=status,
                        priority="med",
                        created_at=now_local(),
                        updated_at=now_local(),
                        source_path=rel_path,
                        source_heading=heading,
                    )
                    session.add(task)
                    session.commit()
                    session.refresh(task)
                    match_id = task.id
                    if status == "done":
                        task.completed_at = now_local()
                        session.add(task)
                        session.commit()
                    stats.tasks_created += 1
                else:
                    stats.tasks_matched += 1
                    stats.tasks_updated += 1
                    _upsert_task_with_id(
                        session,
                        task_id=match_id,
                        title=cand.title,
                        status=status,
                        project=project,
                        source_path=rel_path,
                        source_heading=heading,
                    )
                    if status == "done":
                        task = session.get(Task, match_id)
                        if task and not task.completed_at:
                            task.completed_at = now_local()
                            session.add(task)
                            session.commit()
                seen_ids.add(match_id)

            try:
                upsert_task_id_marker(path, cand.line_index, match_id)
                stats.markers_written += 1
            except Exception:  # noqa: BLE001
                stats.errors += 1
                stats.warnings.append(f"Failed to write marker: {path} line {cand.line_index}")
                continue

    canceled = cancel_missing_tasks(
        file_rel_path=file_rel_path, seen_ids=seen_ids
    )
    if canceled:
        stats.tasks_updated += canceled
    return stats


def cancel_missing_tasks(file_rel_path: str | None = None, seen_ids: set[int] | None = None) -> int:
    if seen_ids is None:
        seen_ids = set()
    updated = 0
    with session_scope() as session:
        stmt = select(Task).where(Task.source_path.is_not(None))
        if file_rel_path:
            stmt = stmt.where(Task.source_path == file_rel_path)
        tasks = list(session.exec(stmt).all())
        for task in tasks:
            if task.id in seen_ids:
                continue
            if task.status != "canceled":
                task.status = "canceled"
                task.updated_at = now_local()
                session.add(task)
                updated += 1
        session.commit()
    return updated
