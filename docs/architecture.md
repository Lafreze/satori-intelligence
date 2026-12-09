# Workspace architecture

Next.js renders the private research workspace. Server components read FastAPI and server actions submit collection edits. A separate Python process collects public source metadata. PostgreSQL with pgvector holds operational state. DuckDB builds portable analysis snapshots.

## Intake and recovery

Each daily cycle requests one latest arXiv page, one GitHub REST response per configured repository and the Hugging Face blog RSS feed. A failed source gets its own receipt, so remaining sources can complete. Live URLs are constructed by the connectors. GitHub authentication uses an optional read-only token. Conditional requests reuse the archived body when a source responds with HTTP 304. The worker honors rate-limit delays and retries transient failures. [GitHub repository API](https://docs.github.com/en/rest/repos/repos#get-a-repository) · [arXiv API terms](https://info.arxiv.org/help/api/tou.html)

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

The system is designed for one local workspace. The front end renders source text without executing markup. Original-source links are validated during normalization. Search uses bound parameters. The API and web containers bind to loopback. The database has no published port.
