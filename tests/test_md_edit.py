"""Tests markdown edit helpers."""

from __future__ import annotations

from pathlib import Path

from agent_bot.md_edit import update_task_line


def test_update_task_line_targets_correct_id(tmp_path: Path):
    path = tmp_path / "tasks.md"
    path.write_text(
        "- [ ] First %% DAYFOLD:TID=1 %%\n- [ ] Second %% DAYFOLD:TID=2 %%\n",
        encoding="utf-8",
    )

    update_task_line(path, task_id=2, checked=True)

    text = path.read_text(encoding="utf-8").splitlines()
    assert text[0].startswith("- [ ] First")
    assert text[1].startswith("- [x] Second")
