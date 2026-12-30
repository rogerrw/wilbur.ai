# Wilbur

Wilbur is an AI agent that searches for and books flights. Describe a trip in plain language, compare the options in a table, and book one after confirming the details.

> **Status:** early development. You can create an account, log in, and start, open and delete chats. The API can stream replies from a local AI model, but the chat screen cannot send messages yet. Wilbur cannot search for or book flights yet.

## What the MVP will do

- Search flights from a free-text chat, one-way or round trip, for one adult
- Compare airlines, prices, fare tiers, times and layovers side by side
- Keep past chats so you can return to them
- Store traveler details encrypted, and keep that saved profile out of the AI model
- Book flights only after you click Confirm

Bookings will use Duffel's test mode, so no real tickets are bought.

## Planned stack

| Part | Technology |
|---|---|
| Web | Next.js, shadcn/ui |
| API | Python, FastAPI |
| Agent | LangGraph, with a local Ollama model |
| Data | Postgres for accounts and bookings, MongoDB for chats |
| Flights | Duffel first, then RouteStack |

## Documentation

- [Design](docs/design.md): scope, architecture, booking flow, security and build order

## Local setup

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 24.15 or later and [Ollama](https://ollama.com/download).

1. Copy the settings file. In `.env`, set both passwords and add your email to `ALLOWED_EMAILS`:

   ```sh
   cp .env.example .env
   ```

2. Start the databases:

   ```sh
   docker compose up -d --wait
   ```

3. With Ollama running, download the model that writes replies (7.6 GB):

   ```sh
   ollama pull qwen3.5:9b
   ```

   To use another model, set `OLLAMA_MODEL` in `.env`.

4. Create or update the database tables:

   ```sh
   cd api
   uv run alembic upgrade head
   ```

5. Start the API, still in `api/`:

   ```sh
   uv run uvicorn wilbur_api.main:create_app --factory --reload --port 8010
   ```

6. In a second terminal, start the web app:

   ```sh
   cd web
   npm install
   npm run dev
   ```

7. Open <http://localhost:3010> and create an account. If something isn't working, check that both databases show `ok` at <http://localhost:8010/health/ready>.

The first reply is slow while Ollama loads the model, and it can take minutes if the computer is short of memory. A reply that takes longer than three minutes is stopped. Run the API as a single process, because it tracks replies in progress in memory.

### Changing the tables

Edit `api/src/wilbur_api/models.py`, then generate a migration from `api/` and review it before applying it:

```sh
uv run alembic revision --autogenerate -m "describe the change"
```

### Checks

Run these from `api/`:

```sh
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest                        # everything; needs the databases, not Ollama
uv run pytest -m "not integration"   # no databases needed
```

Run these from `web/`:

```sh
npm run lint
npm run typecheck
npm test
npm run e2e   # browser tests; needs Google Chrome and the databases
```

The browser tests start their own servers and use temporary databases, so your own data isn't touched.
