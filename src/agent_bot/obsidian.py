"""Obsidian vault file helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from agent_bot.config import get_daily_dir, require_obsidian_vault_path


DAILY_TEMPLATE = ""


def _project_slug(project: str) -> str:
    slug = project.strip().lower()
    slug = re.sub(r"[_\\s]+", "-", slug)
    slug = re.sub(r"[^a-z0-9-]+", "", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug or "project"


def _ensure_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(content, encoding="utf-8")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _insert_under_section(text: str, section_header: str, markdown: str) -> str:
    if not markdown.endswith("\n"):
        markdown = markdown + "\n"

    lines = text.splitlines(keepends=True)
    header_line = section_header.strip()

    header_idx = None
    for i, line in enumerate(lines):
        if line.strip() == header_line:
            header_idx = i
            break

    if header_idx is None:
        if not text.endswith("\n"):
            text += "\n"
        if not text.endswith("\n\n"):
            text += "\n"
        return text + f"{header_line}\n\n{markdown}"

    insert_at = len(lines)
    for j in range(header_idx + 1, len(lines)):
        if lines[j].startswith("## ") and lines[j].strip() != header_line:
            insert_at = j
            break

    if insert_at > 0 and not lines[insert_at - 1].endswith("\n"):
        lines[insert_at - 1] += "\n"

    prefix = "".join(lines[:insert_at]).rstrip("\n") + "\n\n"
    suffix = "".join(lines[insert_at:]).lstrip("\n")
    return prefix + markdown + ("\n" if suffix and not suffix.startswith("\n") else "") + suffix


def ensure_daily_note(note_date: str | date) -> Path:
    if isinstance(note_date, date):
        date_iso = note_date.isoformat()
    else:
        date_iso = date.fromisoformat(note_date).isoformat()
    vault = require_obsidian_vault_path()
    daily_dir = get_daily_dir()
    path = vault / daily_dir / f"{date_iso}.md"
    _ensure_file(path, DAILY_TEMPLATE)
    return path


def append_daily(note_date: str | date, *, markdown: str) -> Path:
    path = ensure_daily_note(note_date)
    if not markdown.endswith("\n"):
        markdown = markdown + "\n"
    text = _read_text(path)
    if text and not text.endswith("\n"):
        text += "\n"
    _write_text(path, text + markdown)
    return path


def ensure_project_file(project: str) -> Path:
    vault = require_obsidian_vault_path()
    slug = _project_slug(project)
    path = vault / "Projects" / f"{slug}.md"
    _ensure_file(path, f"# Project: {project}\n\n## Updates\n")
    text = _read_text(path)
    if "## Updates" not in text:
        text = text.rstrip("\n") + "\n\n## Updates\n"
        _write_text(path, text)
    return path


def append_project_update(project: str, *, markdown: str) -> Path:
    path = ensure_project_file(project)
    text = _read_text(path)
    updated = _insert_under_section(text, "## Updates", markdown)
    _write_text(path, updated)
    return path
