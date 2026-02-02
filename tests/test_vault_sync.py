"""Tests vault sync behavior."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_bot.db import session_scope
from agent_bot.models import Task
from agent_bot.vault_sync import sync_vault
from sqlmodel import select


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / ".obsidian").mkdir()
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(vault))
    monkeypatch.setenv("DAILY_DIR", "Daily")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "agent.db"))
    return vault


def test_sync_creates_markers_and_tasks(env: Path):
    path = env / "notes.md"
    path.write_text("- [ ] Buy milk\n- [x] Done thing\n", encoding="utf-8")

    stats = sync_vault(mode="full")
    assert stats.tasks_created == 2
    text = path.read_text(encoding="utf-8")
    assert "DAYFOLD:TID=" in text

    from sqlmodel import select

    with session_scope() as session:
        tasks = session.exec(select(Task)).all()
        titles = {t.title for t in tasks}
        assert "Buy milk" in titles
        assert "Done thing" in titles


def test_sync_existing_marker_updates_status(env: Path):
    path = env / "notes.md"
    path.write_text("- [ ] Buy wax %% DAYFOLD:TID=5 %%\n", encoding="utf-8")

    sync_vault(mode="full")
    with session_scope() as session:
        task = session.get(Task, 5)
        assert task is not None
        assert task.status == "todo"

    path.write_text("- [x] Buy wax %% DAYFOLD:TID=5 %%\n", encoding="utf-8")
    sync_vault(mode="full")
    with session_scope() as session:
        task = session.get(Task, 5)
        assert task.status == "done"


def test_sync_legacy_marker_and_toggle(env: Path):
    path = env / "legacy.md"
    path.write_text("- [ ] Legacy task <!-- DAYFOLD:TID=9 -->\n", encoding="utf-8")
    sync_vault(mode="full")
    with session_scope() as session:
        task = session.get(Task, 9)
        assert task is not None
        assert task.status == "todo"

    path.write_text("- [x] Legacy task <!-- DAYFOLD:TID=9 -->\n", encoding="utf-8")
    sync_vault(mode="full")
    with session_scope() as session:
        task = session.get(Task, 9)
        assert task.status == "done"


def test_sync_matching(env: Path):
    with session_scope() as session:
        task = Task(title="buy snowboard wax", project="Inbox", status="todo", priority="med")
        session.add(task)
        session.commit()
        session.refresh(task)
        tid = task.id

    path = env / "notes.md"
    path.write_text("- [ ] Buy snowboard wax\n", encoding="utf-8")
    sync_vault(mode="full")
    text = path.read_text(encoding="utf-8")
    assert f"DAYFOLD:TID={tid}" in text


def test_sync_ignores_obsidian_dir(env: Path):
    path = env / ".obsidian" / "ignore.md"
    path.write_text("- [ ] Should ignore\n", encoding="utf-8")
    stats = sync_vault(mode="full")
    assert stats.files_scanned == 0


def test_sync_ignores_hidden_dir(env: Path):
    hidden = env / ".hidden"
    hidden.mkdir()
    path = hidden / "ignore.md"
    path.write_text("- [ ] Should ignore\n", encoding="utf-8")
    stats = sync_vault(mode="full")
    assert stats.files_scanned == 0


def test_sync_cancels_missing(env: Path):
    path = env / "notes.md"
    path.write_text("- [ ] Keep me %% DAYFOLD:TID=7 %%\n", encoding="utf-8")
    sync_vault(mode="full")
    path.write_text("", encoding="utf-8")
    sync_vault(mode="full")
    with session_scope() as session:
        task = session.get(Task, 7)
        assert task.status == "canceled"


def test_sync_full_across_multiple_files(env: Path):
    daily_dir = env / "Daily"
    daily_dir.mkdir()
    daily = daily_dir / "2026-02-02.md"
    daily.write_text("- [ ] Daily task\n", encoding="utf-8")
    other = env / "notes.md"
    other.write_text("- [ ] Other task\n", encoding="utf-8")

    stats = sync_vault(mode="full")
    assert stats.tasks_created == 2
    assert "DAYFOLD:TID=" in daily.read_text(encoding="utf-8")
    assert "DAYFOLD:TID=" in other.read_text(encoding="utf-8")

    other.write_text("", encoding="utf-8")
    sync_vault(mode="full")
    with session_scope() as session:
        task = session.exec(select(Task).where(Task.title == "Other task")).first()
        assert task is not None
        assert task.status == "canceled"
