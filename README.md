# Satori Intelligence

A local-first research workspace for AI papers, open-source repositories and industry updates. Discover records across arXiv, GitHub and official industry blogs, inspect their provenance and keep notes in a personal collection. Ask a question in Research to retrieve ranked evidence and save a report with traceable quotations.

![Satori Intelligence multi-source research workspace](docs/workspace.png)

## Run locally

Install Docker with Compose v2. From a fresh checkout, generate the local database password once and start the stack.

```sh
echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" > .env
docker compose up --build -d
```

Open the [research workspace](http://localhost:3000) or [API documentation](http://localhost:8000/docs). Open [the owner dashboard](http://localhost:3000/admin) and select **Run now** for an immediate first collection. The default schedule is Monday at 22:40 Japan time. Choose a different weekday and time, daily collection or manual only. Manual runs keep the next scheduled time. The ingestion history shows errors if the source is unavailable.

```sh
docker compose logs -f research-worker
docker compose stop
docker compose start
```

Keep the generated password with the existing database volume. For a custom query, batch size or host ports, see [.env.example](.env.example). The default arXiv query is `cat:cs.AI` and each batch contains up to 25 papers. Configure comma-separated GitHub repository names with `GITHUB_REPOS`. RSS collection includes Hugging Face, OpenAI, Google AI and Microsoft Research. Industry records can be filtered by publisher. The database is internal to Compose. The web and API ports bind to loopback.

## Read and inspect

- **Overview and search** combine all three sources. Papers, repositories and industry updates also have dedicated filtered indexes.
- **Research** combines lexical and semantic retrieval, scopes a question by source and date, and preserves the original quotes. Follow live progress, cancel an active request or rerun a project with different settings. Select model synthesis for cited findings in English, Chinese or Japanese when a compatible model is configured.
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
WEB_PORT=3001 API_PORT=8001 docker compose -p satori-fixture up --build -d web research-worker
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --file /fixtures/synthetic.atom
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --source github --file /fixtures/synthetic-repo.json
docker compose -p satori-fixture run --rm --no-deps -v "$PWD/tests/fixtures:/fixtures:ro" worker python -m satori.worker --source rss --file /fixtures/synthetic.rss
```

## Trends and the knowledge graph

Open **Analytics** to compare the last 7, 30 or 90 complete UTC days with the preceding period. Select a technology and source to see publication counts, share change, daily values and records behind either period. **Knowledge graph** lets readers follow a technology to a mentioning document and inspect its topics, attribution and archive receipt. The overview highlights the three most mentioned technologies over the last 30 complete days.

The comparison table shows all tracked technologies for the same period. Publisher counts are based on collected articles. Set browser-local interests and preferred windows in **Preferences**. The graph also links exact arXiv DOI matches to OpenAlex references, with the archived work metadata checksum. Only observed citations are shown. A four-batch budget checks up to 160 papers per full collection cycle. Set an optional `OPENALEX_API_KEY` on the ingestion worker for authenticated requests. Ingestion also archives revisions for four public Hugging Face model cards and observes release, PR and CI metadata for tracked repositories. Run `python -m satori.catalog` to refresh enrichment independently.

In **Knowledge graph → Browse research artifacts**, search for a paper, repository, model, dataset or release. Open either endpoint of a relationship and expand its evidence for the exact excerpt or metadata value, source URL, field, revision, dates and archived SHA-256. Each collection cycle checks up to eight eligible items of each of the four core types, prioritizing tracked papers and their repositories. Coverage grows as sources are revisited.

**Evaluation lab** presents a measured snapshot and individual failure cases for six known-item retrieval questions in English, Chinese and Japanese. To reproduce it against a populated local API, run `python benchmarks/multilingual.py --output apps/web/app/lab/retrieval.json`. Owners can independently review a finished report’s findings against the quoted evidence and export their saved collection with notes and tags from Knowledge.

## Paper experiment comparison

Open **Research → Paper experiment comparison**, or choose two papers from the paper index. The comparison is publicly readable. Paste two versioned arXiv IDs, search indexed titles, then choose the source tables, evaluated methods and optional reference baselines. Results and baseline values link to the original table cells, with row/column coordinates and a SHA-256 fingerprint of the HTML revision. The default pair includes an offline factual extract from the [DeepSeek-V2 table](https://arxiv.org/html/2405.04434v1#S3.T2) and [DeepSeek-V3 table](https://arxiv.org/html/2412.19437v1#S4.T3).

Opening a single paper or choosing a search result prepares the form. Submitting a pair or opening a two-paper permalink starts comparison. The API and Research worker share compressed PostgreSQL table results by arXiv revision and parser version for up to 30 days (512 entries, 512 KiB compressed per entry). Each new HTML parse runs in a short-lived process. Failed extractions can be retried. Existing reports keep their own evidence snapshots.

Live extraction reads versioned arXiv HTML. It recognizes benchmark-by-method matrices, selected transposed benchmark tables and explicit dataset/metric/result columns. Missing HTML, unsupported layouts and missing values are surfaced. Split, metric, unit, protocol, dataset version and other reported conditions govern comparability. Unknowns and ambiguous pairings keep their explanations alongside the original scores. PDF-only and image-based tables require manual inspection.

Owners can attach two paper revisions to a Research question, or save specific table, method and baseline selections directly from the comparison page. The report stores each source cell and its verification result. An optional claim can specify a score, metric, baseline and evaluation condition. Conflicting values and missing evidence retain their source links. Model-assisted questions can cite up to eight verified table cells, prioritizing datasets mentioned in the question. Generated findings are checked against cited excerpts and recognizable score statements against attached tables. Interpretations that cannot be established automatically are marked for review.

The public **Benchmark leaders** page at `/sota` shows the five leading entries plus ties for each supported evaluation protocol. The ingestion worker checks MMMU, MathVista and EvalPlus for new source revisions and preserves the latest successful snapshot for each. Each board includes its source date and pinned dataset or table. Some official boards cover historical evaluations.

## Watchtower and public access

Open **Watchtower** to read published topics and their report history. Public topics offer RSS feeds for all reports and threshold alerts; private topics have no public feed. The owner can create a private topic, choose sources, keywords, optional semantic similarity, daily or weekly Japan time, report language, template, change-count alert and maximum records per report. The first run checks records observed in the last seven days. Later reports distinguish previously unseen documents from new revisions. Excess matches remain eligible for later runs. Each entry links to its original and includes the archived receipt checksum. A change alert appears in the report when its threshold is reached. After a paper enters a topic, subsequent reports can include newly observed code availability, published GitHub releases and explicitly reported reproduction outcomes referring to that paper. Release entries preserve both the paper-to-code evidence and the published tag. Reproduction entries quote the reporting source, including unsuccessful attempts. Previous reports keep their original evidence when a source changes. Paused topics retain their history. Reporting uses stored source metadata and has zero generative-model token cost.

Set `PUBLIC_SITE_URL` on the web service to use a verified custom origin for public RSS links.

Visitors can browse discovery, search, analytics and explicitly published watches. Existing research jobs, notes and raw ingestion logs require an owner session. Publishing a topic makes its entire report history visible. Removing publication makes the topic private again. The interface supports English, Simplified Chinese and Japanese, initially follows the browser language and remembers a manual selection. Source titles and quotations retain the publisher's language.

## Railway deployment

Deploy PostgreSQL with the `pgvector/pgvector:pg17` image and mount a persistent volume at `/var/lib/postgresql/data`. Set `POSTGRES_DB`, `POSTGRES_USER`, a generated `POSTGRES_PASSWORD` and `PGDATA=/var/lib/postgresql/data/pgdata`. Connect the three Python services to that database over the private network with the same credentials and `POSTGRES_HOST`.

| Service | Build directory | Runtime |
| --- | --- | --- |
| api | repository root | Image default on port 8000, pre-deploy command `alembic upgrade head`, health check `/api/v1/health` |
| research-worker | repository root | `python -m satori.research` |
| ingestion-worker | repository root | `python -m satori.worker --due`, fallback cron `45 13 * * 1` UTC (Monday 22:45 JST), restart policy `NEVER` |
| web | `apps/web` | Set `PORT=3000`, `HOSTNAME=0.0.0.0`, `API_BASE_URL=http://api.railway.internal:8000` and a generated `WORKSPACE_PASSWORD`. Add the HTTPS domain to this service. Visitors can browse immediately. Enter the owner password at `/admin` to manage the workspace. |
| synthesis | `deploy/synthesis` | Optional private llama.cpp endpoint on port 8080, with a checksum-verified Qwen2.5 1.5B model |

Railway watch paths are repository-relative. Web watches `/apps/web/**`, synthesis watches `/deploy/synthesis/**`, and the three Python services watch `/satori/**`, `/migrations/**`, `/Dockerfile`, `/.dockerignore`, `/alembic.ini`, `/pyproject.toml` and `/uv.lock`. The research worker checks PostgreSQL for queued and due collections in its existing Research and Watchtower poll. It starts a short-lived collector only when needed. The weekly Railway fallback also checks the stored schedule and exits when nothing is due. Both use the same batch lock. Configure the same source variables on both workers. Watchtower report times are independent.

Keep the API private. Only the web tier authenticates the owner. The public navigation omits the login link. Visit `/admin` directly, save the desired schedule and inspect the latest batch. The counts summarize source receipts. Catalog enrichment is best effort and logs deferred upstream requests separately.

For model-assisted reports set `RESEARCH_MODEL_URL=http://synthesis.railway.internal:8080/v1` and `RESEARCH_MODEL=qwen2.5-1.5b-instruct-q4_k_m` on the API and research worker. An alternative OpenAI-compatible endpoint needs support for JSON response mode. Set its optional `RESEARCH_MODEL_KEY` on the research worker. Selecting synthesis sends the question, passage titles and excerpts to that endpoint. The default evidence brief runs entirely in the application. The Railway llama.cpp service unloads its model after 120 idle seconds and reloads it for the next generation.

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
uv run python -m satori.embeddings --prepare
uv run alembic upgrade head
uv run python -m satori.worker --once
uv run uvicorn satori.api:app --reload
```

In another terminal, run `uv run python -m satori.research` for continuous embedding updates and queued projects. The first Docker build downloads and verifies the encoder automatically. Start the web app in its own terminal. Its server connects to the API on port 8000 by default. Set `API_BASE_URL` to override the origin.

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

This release covers the multi-source intelligence feed, single-user knowledge collection and local data exports. Scheduled arXiv discovery polls a bounded recent batch. Historical backfill fills larger windows. GitHub history starts with the first observation of each configured repository. An RSS source can expose only the records currently in its feed.

Ranked search uses English metadata and a CPU encoder. Research uses titles and abstracts or feed descriptions. Its citation checks establish the origin of each excerpt. Readers can assess how well it supports an interpretation. Watchtower runs recurring evidence updates in the research worker. A sustained 30-day operations baseline requires a continuously running deployment.

See the [architecture notes](docs/architecture.md) for data contracts, failure handling and API routes. arXiv descriptive metadata is available under CC0. Original article licenses apply to paper content. The worker retrieves metadata and links to the versioned abstract page. [arXiv API Terms of Use](https://info.arxiv.org/help/api/tou.html)
