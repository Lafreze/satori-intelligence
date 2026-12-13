# Workspace architecture

Next.js renders public discovery and a private owner workspace. Server components read FastAPI and server actions submit collection edits. A separate Python process collects public source metadata. PostgreSQL with pgvector holds operational state. DuckDB builds portable analysis snapshots.

## Intake and recovery

Each collection requests one latest arXiv page, one GitHub REST response per configured repository and the configured blog feeds. Collection defaults to weekly on Monday at 22:40 JST. The owner can change the schedule or queue a manual run in the private dashboard. A failed source gets its own receipt, so remaining sources can complete. Live URLs are constructed by the connectors. GitHub authentication uses an optional read-only token. Conditional requests reuse the archived body when a source responds with HTTP 304. The worker honors rate-limit delays and retries transient failures. [GitHub repository API](https://docs.github.com/en/rest/repos/repos#get-a-repository) · [arXiv API terms](https://info.arxiv.org/help/api/tou.html)

A PostgreSQL advisory lock serializes intake. Commit the running receipt first, then save the exact response bytes and SHA-256 before parsing. Invalid entries retain their positions in the archived payload. The worker atomically applies valid documents and finalizes run counts. It recovers abandoned receipts when it next obtains the lock.

An arXiv ID identifies a paper across revisions. An immutable GitHub repository ID survives renames. An RSS GUID identifies an item within the configured publisher feed, with its canonical link as fallback. Revisions compare source version and update time. For equal source timestamps, repository or RSS metadata can change on a subsequent observation. Replaying an old receipt retains its original observation identity. Cross-source matches remain separate records.

## Historical collection

Backfill sorts by submission time within a closed, inclusive UTC date window. The requested query, dates, page size and offset determine a page URL. Its completed receipt and archived OpenSearch metadata form the durable checkpoint. A failed or partial page is retried on the next invocation. A page budget bounds new requests per command. The importer splits windows above 10,000 matches into disjoint date ranges to avoid deep upstream offsets. A single day above that threshold requires a narrower query. Newly revised or recategorized source records can change a historical result set. The source does not offer snapshot isolation. [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html)

## Tables and time semantics

| Table | Contents |
| --- | --- |
| `raw_objects` | Original Atom, JSON or RSS bytes keyed by SHA-256 |
| `ingestion_runs` | Request, timestamps, status, counts, structured issues, raw key, ETag and original receipt for replays |
| `documents` | Current normalized record, source ID, canonical link, provider timestamps, attributes and originating receipt |
| `repo_snapshots` | Stars, forks and open issues per document and original observation run |
| `bookmarks` | Personal notes, tags and saved time keyed by document ID |

Source update time orders discovery. Collection views order by save time. The analytics page groups publications or repository creations by UTC date. Intake success is the fraction of finished live requests with completed status in the selected period. Historical backfill contributes requests. Local files and identified replays are excluded. Receipts created before migration 0002 lack replay lineage and can include earlier replays.

## Portable local data

The export command uses one read-only, repeatable-read PostgreSQL transaction. It verifies every archived checksum, streams source tables into typed Parquet files and aggregates those files with DuckDB. The staging directory becomes visible at its final name after the manifest and all datasets have been written.

| Layer | Datasets |
| --- | --- |
| Bronze | Original bytes keyed by SHA-256 |
| Silver | Normalized documents, ingestion receipts and historical repository observations |
| Gold | Daily publication counts by source and primary topic, and intake totals grouped by source and status |

Each export is a full snapshot in a new directory. Personal collection content stays in PostgreSQL. Join the silver files through document IDs and run IDs, then resolve a raw response through its checksum. Use PostgreSQL backups for application recovery.

## HTTP surface

| Method and route under `/api/v1` | Response or operation |
| --- | --- |
| `GET /health` | Database readiness |
| `GET /overview` | Index counts, source coverage, primary categories and latest receipt |
| `GET /documents`, `GET /search` | Paginated literal keyword search with `source`, `topic`, `saved`, `page` and `page_size` |
| `GET /documents/{id}` | Current normalized record, collection state and provenance |
| `GET /repositories/{id}/snapshots` | Timestamped repository observations, newest first |
| `GET /runs` | Recent receipts, error stages and raw checksums |
| `PUT /collections/default/items/{id}` | Save a record, optionally set note and tags |
| `DELETE /collections/default/items/{id}` | Remove the collection reference |
| `GET /analytics?days=30` | Collection quality and publication volume over 1–90 UTC days |

The application manages one workspace. The front end renders source text without executing markup. Original-source links are validated during normalization. Search uses bound parameters. The API and web containers bind to loopback. The database has no published port.


## Ranked search and research projects

`GET /api/v1/search/ranked` accepts a query, mode, source, topic and date bounds. PostgreSQL indexes a stored English tsvector. The research worker indexes current title and abstract text using a checksum-pinned 256-dimensional CPU encoder. A model or ingestion revision mismatch excludes the obsolete vector until it is rebuilt. Semantic retrieval uses exact cosine distances with pgvector. Hybrid search combines up to 50 candidates per channel with reciprocal rank fusion (k = 60). The API includes channel ranks and eligible/indexed totals. [Encoder model card](https://huggingface.co/minishlab/potion-base-8M) · [pgvector](https://github.com/pgvector/pgvector)

`POST /api/v1/research` accepts an idempotency UUID and returns a durable project. `GET /api/v1/research/{id}/events` streams the timeline with resumable event IDs. The detail, timeline and report endpoints also support polling. A PostgreSQL advisory lock coordinates workers. Cancellation is checked at each persisted transition. An interrupted model call goes to review and requires an explicit rerun.

Evidence snapshots preserve document identity, revision, receipt, raw checksum, field and quote offsets. Before synthesis the worker re-parses the archived input and checks the passage against that original revision. The report retains the text even when a document is later updated. An optional single model call uses an output cap of 128–1600 tokens. Invalid references, interrupted generation and an empty scope have explicit outcomes. The interface distinguishes model interpretations from source text. Excerpt verification does not evaluate factual entailment.


## Recurring updates and web permissions

The research worker selects one active due watch under a PostgreSQL row lock with SKIP LOCKED. Report insertion, per-document observation snapshots and the next due time commit in one transaction. Restarts retry uncommitted work. After downtime, a catch-up report compares the current versions against the last reported observations and schedules the next wall-clock slot in Asia/Tokyo. Intermediate versions that changed between observations are not reconstructed. A report's cap bounds the number of records and the in-app alert threshold controls the report flag.

Only Next.js has a public Railway domain. Public document reads exclude bookmark fields. The public Watchtower query applies the visibility condition on the server even for a directly requested topic ID. Mutating server actions, private pages and research event streams verify the owner session. The web service issues an expiring, signed HttpOnly cookie with SameSite=Strict and Secure on Railway, rejects cross-origin writes and limits password attempts per web instance. Rotating the owner password invalidates existing sessions. Four simultaneous ranked queries are allowed per API process. Compose binds to loopback and supports explicit trusted local owner mode. Railway disables this bypass.

## Technology trends and graph evidence

Migration 0005 adds a versioned vocabulary of nine technologies and backfills one mention per document and technology. A PostgreSQL trigger refreshes mentions in the document write transaction on insert or text revision. Case-insensitive, word-bounded aliases match titles and abstracts. Each match retains its exact text and field, preferring the title. Metadata relationships use the source's author, owner, publisher and category fields.

`/api/v1/insights/trends` compares two adjacent complete UTC windows of 7, 30 or 90 days by source publication date (creation date for repositories). The denominator includes all indexed documents for the selected source and window. A document can count towards several technologies. A missing denominator leaves the share difference undefined. Repository star changes use the first and last observations inside the window. With a single observation only the observation count is reported.

`/api/v1/insights/graph` accepts a technology or a document ID. Technology results can inherit a trend's source and period. Paginated evidence interleaves sources by recency within each source; record relationships include the live revision, receipt, archived checksum, exact matching phrase or attribution and original URL. Both endpoints use public source tables.
