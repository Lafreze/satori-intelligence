# Satori Intelligence

A local-first research workspace for AI papers, open-source repositories and industry updates. Discover records across arXiv, GitHub and the Hugging Face blog, inspect their provenance and keep notes in a personal collection.

![Satori Intelligence multi-source research workspace](docs/workspace.png)

## Run locally

Install Docker with Compose v2. From a fresh checkout, generate the local database password once and start the stack.

```sh
echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" > .env
docker compose up --build -d
```

Open the [research workspace](http://localhost:3000) or [API documentation](http://localhost:8000/docs). The worker polls all three sources on startup. Refresh the brief after the first run completes. The ingestion history shows errors if the source is unavailable.

```sh
docker compose logs -f worker
docker compose stop
docker compose start
```

Keep the generated password with the existing database volume. For a custom query, batch size, polling interval or host ports, see [.env.example](.env.example). The default arXiv query is `cat:cs.AI`, the latest batch contains up to 25 papers and the polling interval is 24 hours. Configure comma-separated GitHub repository names with `GITHUB_REPOS`. The RSS source is the official Hugging Face blog. The database is internal to Compose. The web and API ports bind to loopback.

## Read and inspect

- **Overview and search** combine all three sources. Papers, repositories and industry updates also have dedicated filtered indexes.
- **Source records** link to the original and include publication, update and ingestion times. Repository records include language, license and historical star, fork and issue counts.
- **Knowledge** saves a reference to a record together with personal notes and tags. Search the collection by title, description, note or tag.
- **Analytics and ingestion runs** show observed publication volume, collection quality, raw checksums and validation issues.

Fetch a batch on demand or replay the original bytes from a recorded run. Replace `1` with a run ID from the dashboard.

```sh
docker compose run --rm worker python -m satori.worker --once
docker compose run --rm worker python -m satori.worker --replay 1
```

For an offline smoke run, start the web service and import the explicitly synthetic fixtures. Use a separate Compose project to keep fixture papers in a separate volume.

```sh
WEB_PORT=3001 API_PORT=8001 docker compose -p satori-fixture up --build -d web
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --file /fixtures/synthetic.atom
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --source github --file /fixtures/synthetic-repo.json
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --source rss --file /fixtures/synthetic.rss
```

## Historical backfill and analysis

Backfill an inclusive UTC date range. Re-run the same command to resume using completed page receipts. The output reports whether the entire range was covered. The page budget limits new requests per invocation.

```sh
docker compose run --rm worker python -m satori.backfill --since 2026-11-01 --until 2026-11-07 --page-size 100 --max-pages 10
docker compose run --rm worker python -m satori.worker --source github --once
```

Export the raw archive, normalized records, repository observations and daily aggregates to a new snapshot directory. Set the container UID and GID to the owner of the output folder.

```sh
mkdir -p output
docker compose run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/output:/exports" worker python -m satori.export /exports/first-snapshot
```

Use DuckDB to query the exported data independently of the application.

```sql
SELECT day, source, sum(documents) AS documents
FROM read_parquet('output/first-snapshot/gold/publication_counts.parquet')
GROUP BY day, source ORDER BY day DESC, source;
```

## Repository layout

```text
apps/web/           Next.js App Router, TypeScript, Tailwind, UI and browser tests
satori/connectors/ arXiv, GitHub and RSS fetch and normalization
satori/            Worker, intake transactions, schema and FastAPI read API
migrations/        Versioned Alembic migrations
tests/             Connector, PostgreSQL integration and API tests with synthetic source fixtures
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

Set `TEST_DATABASE_URL` to a **separate test database** whose role can create the vector extension and temporary schemas. Each database test creates and removes its own schema. Run the browser suite against a running workspace with at least one paper, repository, RSS item and recorded run in a dedicated smoke-test workspace.

```sh
uv run ruff check satori migrations tests
uv run pytest -q
pnpm --dir apps/web typecheck
pnpm --dir apps/web build
pnpm --dir apps/web exec playwright install chromium
pnpm --dir apps/web smoke
```

The [acceptance measurements](benchmarks/README.md) record the dataset, replay result and reproducible search latency test.

## Scope and next milestone

This release covers the multi-source intelligence feed, single-user knowledge collection and local data exports. Daily arXiv discovery polls a bounded recent batch. Historical backfill fills larger windows. GitHub history starts with the first observation of each configured repository. An RSS source can expose only the records currently in its feed.

Search uses literal keywords. Hybrid retrieval, model-generated analysis and evidence-grounded research projects form the next research milestone. A sustained 30-day operations baseline requires a continuously running deployment.

See the [architecture notes](docs/architecture.md) for data contracts, failure handling and API routes. arXiv descriptive metadata is available under CC0. Original article licenses apply to paper content. The worker retrieves metadata and links to the versioned abstract page. [arXiv API Terms of Use](https://info.arxiv.org/help/api/tou.html)
