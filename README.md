# GoodLight

A personal project with two goals: to learn how agent loops work by building one from scratch, and to build a photoshoot planning tool I actually use for my photography hobby.

You describe a shoot in a sentence ("Architecture in Miami tomorrow"). A Claude agent pulls out the subject, place, day, and time, asks a follow-up question when something is missing, and suggests locations for you to review. The plan then grows into a shot list, a shoot-day schedule, gear, mood board, people, and a printable PDF, with the weather forecast and sun times for the day.

## Features

- **Agent sessions** – a tool-using Claude loop that plans and edits the shoot through conversation.
- **Locations** – place search and geocoding (Nominatim, Photon), cached in Postgres.
- **Shot list and schedule** – drag shots between locations and setups; a timeline built around the light.
- **Light and weather** – sunrise, sunset, golden and blue hour, and the forecast for the shoot window.
- **Gear** – camera and lens catalog seeded from Lensfun.
- **Mood board** – Pinterest search and saved references.
- **People** – contacts and who is on each shoot.
- **PDF export** – the plan, timeline chart, and conditions, printed with headless Chromium.

## Tech stack

| Area | Technology |
| --- | --- |
| Backend | Python 3.14, FastAPI, Uvicorn |
| Agent | Claude on Amazon Bedrock via the Anthropic Python SDK |
| Database | PostgreSQL 16 (psycopg), Flyway migrations in Docker |
| Frontend | React, Vite, Tailwind CSS |
| Tests | pytest, Vitest |

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python 3.14 if missing)
- Node.js and npm
- Docker with Docker Compose v2
- An AWS account with Amazon Bedrock access to a Claude model, and a Bedrock API key

## Getting started

```bash
git clone <repository-url>
cd photoshoot_planning

uv sync                              # Python dependencies
make chromium                        # headless Chromium for PDF export (once per machine)
(cd frontend && npm install)         # frontend dependencies

cp .env.example .env                 # then fill in your values
make appup                           # Postgres + migrations + API + frontend
```

- Frontend: <http://localhost:5173>
- API: <http://localhost:8000> (docs at `/docs`)

`make appdown` stops everything. See [`.env.example`](.env.example) for the variables: AWS region, Bedrock key and model ID, Postgres credentials, and a `WIKIMEDIA_CONTACT` for location photos.

## Common commands

| Command | What it does |
| --- | --- |
| `make appup` / `make appdown` | Start / stop the database, API, and frontend. |
| `make be` / `make stopbe` | Start / stop only Postgres (with migrations). |
| `make fe` | Run only the Vite dev server. |
| `make migrate` | Apply pending database migrations. |
| `make dbrefresh` | **Erase all data**, rebuild the schema, and load test data. |

## Tests

```bash
uv run pytest                        # backend; no AWS or Postgres needed
cd frontend && npm test && npm run lint
```

## Contributing notes

Coding rules live in [`CLAUDE.md`](CLAUDE.md) and [`.cursor/rules/`](.cursor/rules/). The design system is in [`DESIGN.md`](DESIGN.md). Migrations are in [`database/migrations`](database/migrations).
