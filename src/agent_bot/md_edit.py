"""Markdown line editing utilities."""

from __future__ import annotations

from pathlib import Path
import re

from agent_bot.vault_tasks import MARKER_RE


def upsert_task_id_marker(file_path: Path, line_index: int, task_id: int) -> None:
    if ".obsidian" in file_path.parts:
        return
    text = file_path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    if line_index < 0 or line_index >= len(lines):
        return
    line = lines[line_index]
    if MARKER_RE.search(line):
        return
    newline = "\n" if line.endswith("\n") else ""
    base = line.rstrip("\n")
    lines[line_index] = f"{base} %% DAYFOLD:TID={task_id} %%{newline}"
    file_path.write_text("".join(lines), encoding="utf-8")


def update_task_line(
    file_path: Path,
    *,
    task_id: int,
    checked: bool | None = None,
    title: str | None = None,
) -> None:
    if ".obsidian" in file_path.parts:
        return
    text = file_path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        m = MARKER_RE.search(line)
        if not m:
            continue
        marker_id = m.group(1) or m.group(2)
        if not marker_id or int(marker_id) != task_id:
            continue
        marker_text = m.group(0)
        newline = "\n" if line.endswith("\n") else ""
        base = line.rstrip("\n")
        prefix, _marker_part = base.split(marker_text, 1)
        if checked is not None:
            if prefix.strip().startswith("- [x]"):
                prefix = prefix.replace("- [x]", "- [ ]", 1) if not checked else prefix
            elif prefix.strip().startswith("- [ ]"):
                prefix = prefix.replace("- [ ]", "- [x]", 1) if checked else prefix
        if title is not None:
            # replace text after checkbox
            checkbox_match = re.match(r"^(\s*-\s*\[[ xX]\]\s*)(.*)$", prefix)
            if checkbox_match:
                prefix = checkbox_match.group(1) + title
        lines[i] = f"{prefix}{marker_text}{newline}"
        file_path.write_text("".join(lines), encoding="utf-8")
        return


def append_task_line(file_path: Path, *, title: str, task_id: int, checked: bool = False) -> None:
    if ".obsidian" in file_path.parts:
        return
    file_path.parent.mkdir(parents=True, exist_ok=True)
    checkbox = "[x]" if checked else "[ ]"
    line = f"- {checkbox} {title} %% DAYFOLD:TID={task_id} %%\n"
    if file_path.exists():
        text = file_path.read_text(encoding="utf-8")
        if text and not text.endswith("\n"):
            text += "\n"
        file_path.write_text(text + line, encoding="utf-8")
    else:
        file_path.write_text(line, encoding="utf-8")
