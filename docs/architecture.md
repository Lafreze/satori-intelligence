# Phase 1 architecture

## Implementation plan

1. Migrate a PostgreSQL schema for intake runs, original Atom bytes and normalized papers. Verify parsing, replay and revision ordering against a real database.
2. Publish the read API and connect a Next.js workspace to it. Exercise the complete reader workflow in Chromium.
3. Package the same services for Compose and run migration, integration and browser checks in CI.

## Decisions and assumptions

A single-user, local workspace runs one FastAPI read service and one scheduled Python worker sharing the same domain model. The initial source is the arXiv metadata API. A polling cycle imports the most recently updated matching records in one bounded request. This first slice supports discovery and source inspection. Historical backfill and additional sources are later milestones.

Store exact Atom bytes in PostgreSQL for transactional durability and simple backups at this volume. SHA-256 identifies a payload, and each run preserves its query, fetch time and payload reference. Source abstracts are attributed to authors. No model-generated assertions enter the feed.

## Collection and recovery

1. A session-level PostgreSQL advisory lock serializes ingestion on this database. The worker marks an abandoned running job as failed before beginning a new one.
2. Commit a running receipt, then request one bounded Atom page. The connector waits at least three seconds before each live request, uses a single connection at a time, and retries transient errors with backoff. A server-specified retry delay extends the wait. Operators running other arXiv clients must coordinate their combined traffic. [arXiv API Terms of Use](https://info.arxiv.org/help/api/tou.html)
3. Store the exact successful response under its SHA-256 checksum and attach it to the run in one transaction. A network failure retains a failed receipt. A malformed Atom payload remains available for diagnosis.
4. Parse XML with DTDs and entities disabled. Validate each record with Pydantic, including its versioned arXiv identifier, timezone-aware timestamps, authors and categories. Invalid entries receive a structured issue with the entry position in the archived payload.
5. Upsert valid papers and finalize counts in the same transaction. The unique key is the pair of source and versionless external ID. An incoming revision replaces the current row only when its version and source update time sort later. Replaying older input preserves the latest record and its provenance.
6. Completed, partial and failed receipts are readable through the API. On process interruption PostgreSQL rolls back the unfinished transaction and releases the lock. The next run finalizes the interrupted receipt. A run with an archived payload can be replayed offline.

## Storage and trust boundaries

| Table | Contents |
| --- | --- |
| `raw_objects` | Original response bytes and content-addressed key |
| `ingestion_runs` | Request URL, lifecycle, timestamps, counts, structured errors and raw response key |
| `documents` | Current normalized paper, original abstract, authors, versioned source URL, source timestamps, ingestion timestamp, categories and originating run |

All normalized text is untrusted. React renders it as text. Source links are constructed from validated arXiv IDs. Rendering a paper makes no fetches to URLs embedded in its abstract. The API uses bound SQL parameters. Credentials enter containers through environment variables. The application is intended for a single local operator.

The initial migration enables pgvector. This release uses literal keyword search. Embeddings, model providers and a research agent can be introduced after retrieval quality can be measured. The archive, connector and writer run without FastAPI or a browser.

## HTTP surface

| Method and route | Response |
| --- | --- |
| `GET /api/v1/health` | Readiness check against the migrated database |
| `GET /api/v1/overview` | Counts grouped by primary category and the latest ingestion receipt |
| `GET /api/v1/documents` | Items, total, page and page size. Optional title/abstract query and primary-topic filter |
| `GET /api/v1/documents/{id}` | Normalized paper and provenance |
| `GET /api/v1/runs` | Recent receipts, newest first, with per-entry errors and raw SHA-256 |

Page numbers begin at one. Page size defaults to 10 and is capped at 100. The feed sorts by source update time and then by internal ID for ties. Date labels use UTC. The API is read-only. The worker CLI owns imports and replays.

## Validation

Pytest exercises raw-byte retention, concurrent replay, stale revisions, invalid input, source failures, rate-limit retries, pagination and filtering. Browser tests exercise the production interface on desktop and mobile with a live API. CI starts Compose and imports a synthetic feed so the integration suite can run independently of arXiv availability.
