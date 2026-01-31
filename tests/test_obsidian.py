from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_bot.obsidian import (  # noqa: E402
    append_daily,
    append_project_update,
    ensure_daily_note,
    ensure_project_file,
)


@pytest.fixture()
def vault(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path))
    monkeypatch.setenv("DAILY_DIR", "Daily")
    return tmp_path


def test_daily_note_created_and_appended(vault: Path):
    d = date(2026, 1, 28)
    path = ensure_daily_note(d)
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "# 2026-01-28" in text
    assert "## Task Updates" in text

    path2 = append_daily(d, section="## Task Updates", markdown="- [ ] (1) Test")
    assert path2 == path
    text2 = path.read_text(encoding="utf-8")
    assert "- [ ] (1) Test" in text2


def test_project_file_created_and_appended(vault: Path):
    path = ensure_project_file("My Project")
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "## Updates" in text

    path2 = append_project_update("My Project", markdown="- 2026-01-28 10:00 Created task (1): X")
    assert path2 == path
    text2 = path.read_text(encoding="utf-8")
    assert "Created task (1): X" in text2

