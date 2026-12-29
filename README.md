# Wilbur

Wilbur is an AI agent that searches for and books flights. Describe a trip in plain language, compare the options in a table, and book one after confirming the details.

> **Status:** design stage. There is no runnable code yet.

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

Setup instructions will be added with the first milestone.
