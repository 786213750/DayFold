"""Typer CLI entry points."""

from __future__ import annotations

from datetime import date

import typer

from agent_bot.db import session_scope
from agent_bot.task_store import (
    cancel_task,
    complete_task,
    create_task,
)
import httpx

app = typer.Typer(add_completion=False)
sync_app = typer.Typer()
app.add_typer(sync_app, name="dayfold")


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


@app.command("add-task")
def add_task_cmd(
    title: str = typer.Argument(...),
    project: str = typer.Option(None, "--project", help="Project name"),
    priority: str = typer.Option("med", "--priority", help="high|med|low"),
    due: str = typer.Option(None, "--due", help="YYYY-MM-DD"),
    tags: str = typer.Option(None, "--tags", help="Comma-separated"),
    notes: str = typer.Option(None, "--notes"),
):
    if priority not in {"high", "med", "low"}:
        raise typer.BadParameter("--priority must be one of: high, med, low")

    due_date = _parse_date(due) if due else None

    with session_scope() as session:
        if not project:
            project = "Daily Tasks"
        task = create_task(
            session,
            title=title,
            project=project,
            priority=priority,
            due_date=due_date,
            tags=tags,
            notes=notes,
        )

    typer.echo(f"Created task {task.id} in project '{task.project}'")


@app.command("done-task")
def done_task_cmd(task_id: int = typer.Argument(...)):
    with session_scope() as session:
        task = complete_task(session, task_id=task_id)

    typer.echo(f"Completed task {task.id}")


@app.command("cancel-task")
def cancel_task_cmd(task_id: int = typer.Argument(...)):
    with session_scope() as session:
        task = cancel_task(session, task_id=task_id)

    typer.echo(f"Canceled task {task.id}")


@app.command("chat")
def chat_cmd(
    message: str = typer.Argument(...),
    session_id: str = typer.Option("cli", "--session-id"),
    api_url: str = typer.Option("http://127.0.0.1:8000/chat", "--api-url"),
    interactive: bool = typer.Option(False, "--interactive", "-i"),
    timeout: int = typer.Option(120, "--timeout", help="Seconds"),
):
    def send(msg: str) -> str:
        try:
            response = httpx.post(
                api_url, json={"session_id": session_id, "message": msg}, timeout=timeout
            )
            response.raise_for_status()
        except Exception as e:  # noqa: BLE001
            typer.secho(f"Chat request failed: {type(e).__name__}: {e}", fg=typer.colors.RED)
            raise typer.Exit(code=1)
        data = response.json()
        return data.get("reply", "")

    reply = send(message)
    typer.echo(reply)

    if interactive:
        while True:
            next_msg = typer.prompt("You", prompt_suffix=": ")
            if next_msg.strip().lower() in {"exit", "quit", "q"}:
                break
            reply = send(next_msg)
            typer.echo(reply)


@sync_app.command("sync")
def sync_cmd(file: str = typer.Option(None, "--file", help="Relative path in vault")):
    from agent_bot.vault_sync import sync_vault

    if file:
        typer.echo("Note: file-specific sync is disabled; running full sync.")
    stats = sync_vault(mode="full")
    typer.echo(
        f"Scanned {stats.files_scanned} files, {stats.tasks_seen} tasks "
        f"(created {stats.tasks_created}, matched {stats.tasks_matched}), "
        f"markers written {stats.markers_written}, errors {stats.errors}"
    )


def main() -> None:
    app()
