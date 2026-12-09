# Satori Intelligence

A local-first research workspace for discovering AI papers and tracing each record to its source. A Python worker collects arXiv metadata, FastAPI serves the paper index, and Next.js renders the reading interface.

![Satori Intelligence overview with papers collected from arXiv](docs/workspace.png)

## Run locally

Install Docker with Compose v2. From a fresh checkout, generate the local database password once and start the stack.

```sh
echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" > .env
docker compose up --build -d
```

Open the [research workspace](http://localhost:3000) or [API documentation](http://localhost:8000/docs). The worker fetches its first batch on startup. Refresh the brief after the first run completes. The ingestion history shows errors if the source is unavailable.

```sh
docker compose logs -f worker
docker compose stop
docker compose start
```

Keep the generated password with the existing database volume. For a custom query, batch size, polling interval or host ports, see [.env.example](.env.example). The default query is `cat:cs.AI`, the batch size is 25 and the polling interval is 24 hours. The database is internal to Compose. The web and API ports bind to loopback.

## Read and inspect

- **Overview** features the most recently updated indexed paper, library totals, primary-subject distribution and a research feed.
- **Paper index** searches titles and author abstracts, filters by primary category, and paginates in descending source-update order.
- **Paper record** preserves original authorship, versioned source URL, timestamps, ingestion run ID and schema version.
- **Ingestion runs** shows per-run results, validation errors and checksums of archived Atom responses. The interface supports mobile navigation and a persistent light or dark theme.

Fetch a batch on demand or replay the original bytes from a recorded run. Replace `1` with a run ID from the dashboard.

```sh
docker compose run --rm worker python -m satori.worker --once
docker compose run --rm worker python -m satori.worker --replay 1
```

For an offline smoke run, start the web service and import the explicitly synthetic test fixture. Use a separate Compose project to keep fixture papers in a separate volume.

```sh
WEB_PORT=3001 API_PORT=8001 docker compose -p satori-fixture up --build -d web
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --file /fixtures/synthetic.atom
```

## Repository layout

```text
apps/web/           Next.js App Router, TypeScript, Tailwind, UI and browser tests
satori/connectors/ arXiv request, response parsing and normalization
satori/            Worker, intake transactions, schema and FastAPI read API
migrations/        Versioned Alembic migrations
tests/             Connector, PostgreSQL integration and API tests with synthetic Atom data
docs/              Architecture decisions and workspace preview
.github/workflows/ Compose build, database tests and browser checks
```

## Development and verification

Python 3.11, uv, Node.js 24 and pnpm 10 are used in CI. For development outside Compose, set `DATABASE_URL` to a PostgreSQL connection URL using the `postgresql+psycopg` driver. Install the pgvector extension files in that PostgreSQL installation before migrating.

```sh
uv sync --frozen --python 3.11
uv run alembic upgrade head
uv run python -m satori.worker --once
uv run uvicorn satori.api:app --reload
```

In a second terminal, start the web app. Its server connects to the API on port 8000 by default. Set `API_BASE_URL` to override the origin.

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Set `TEST_DATABASE_URL` to a **separate test database** whose role can create the vector extension and temporary schemas. Each database test creates and removes its own schema. Run the browser suite against a running workspace with at least one indexed paper and a recorded run.

```sh
uv run ruff check satori migrations tests
uv run pytest -q
pnpm --dir apps/web typecheck
pnpm --dir apps/web build
pnpm --dir apps/web exec playwright install chromium
pnpm --dir apps/web smoke
```

## Scope and next milestone

Phase 1 delivers an arXiv metadata pipeline and local reading dashboard. Polling observes the newest matching batch, so a busy category can publish more records between polls than the configured batch can capture. The next milestone is checkpointed backfill followed by GitHub and RSS connectors. Hybrid retrieval, generated research reports and multi-user access are later releases. The operational targets for 30-day availability and a 10,000-document corpus require longitudinal testing.

See the [architecture notes](docs/architecture.md) for data contracts, failure handling and API routes. arXiv descriptive metadata is available under CC0. Original article licenses apply to paper content. The worker retrieves metadata and links to the versioned abstract page. [arXiv API Terms of Use](https://info.arxiv.org/help/api/tou.html)
