# ai-agent-bot (Milestone 3)

Task-only personal assistant. Tasks live in Obsidian as checkboxes; the DB tracks IDs and state.

## Setup

1) Install uv (if you don't have it yet):

```bash
python -m pip install --user uv
```

2) Create a virtualenv and install dependencies:

```bash
uv venv
uv pip install -e .
```

3) Create a `.env` (see example below) and set `OBSIDIAN_VAULT_PATH` to your vault folder.

4) Run the CLI:

```bash
uv run agent --help
```

## Example `.env`

```ini
OBSIDIAN_VAULT_PATH=C:\\Path\\To\\Your\\Obsidian\\Vault
DAILY_DIR=Daily
TIMEZONE=America/Vancouver
DB_PATH=./data/agent.db
OPENAI_API_KEY=sk-...
MODEL=gpt-4o-mini
```

## Example commands

```bash
uv run agent add-task "Buy groceries" --project "Daily Tasks" --priority med --due 2026-01-28
uv run agent done-task 1
uv run agent cancel-task 2
uv run agent chat "Add a task buy groceries for project Home due 2026-01-28"
uv run agent chat "What is my day like" --interactive
uv run agent dayfold sync
```

## Tests

```bash
uv run pytest
```

## API (Milestone 2)

Run the chat API:

```bash
uv run uvicorn agent_bot.api:app --reload --app-dir src
```

Example curl (add task):

```bash
curl -X POST http://127.0.0.1:8000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"session_id\":\"demo\",\"message\":\"Add a task buy groceries for project Home due 2026-01-28\"}"
```

Example curl (brief today):

```bash
curl -X POST http://127.0.0.1:8000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"session_id\":\"demo\",\"message\":\"brief today\"}"
```

Example curl (brief tomorrow / next monday):

```bash
curl -X POST http://127.0.0.1:8000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"session_id\":\"demo\",\"message\":\"brief tomorrow\"}"
```

```bash
curl -X POST http://127.0.0.1:8000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"session_id\":\"demo\",\"message\":\"brief next monday\"}"
```

Example agent queries (uses structured tools under the hood):

- "Show me done tasks in Airbnb"
- "What’s left in Apply for job?"
- "Stats for Coding plan today"

## CLI chat

```bash
uv run agent chat "Add a task buy groceries for project Home due 2026-01-28"
```

## Obsidian sync

Sync tasks from your vault and attach stable IDs:

```bash
uv run agent dayfold sync
```

Marker format:

- Each checkbox task line gets an inline marker: `%% DAYFOLD:TID=123 %%`
- Existing markers are used to upsert the DB
- Unmarked tasks are auto-matched with a high-confidence threshold (0.92); otherwise a new task is created and a marker is written

## Notes

- Obsidian is the source of truth for task content.
- Default project is `Daily Tasks` when not provided.
- Briefs are runtime-only and do not write to Obsidian.
- Brief requests automatically sync the vault before generating a brief.
- Dayfold does not write daily note headers; daily note structure is user-owned.
- Read queries use a single structured tool (`query_tasks`) and project stats use `project_stats`.
