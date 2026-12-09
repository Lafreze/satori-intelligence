# Local acceptance measurements

Measured on December 9, 2026 with a local PostgreSQL 18 instance, one FastAPI process and a loopback HTTP client on Apple Silicon. The populated dataset was exported independently to Parquet and checked with DuckDB.

| Check | Observed result |
| --- | --- |
| Unique indexed records | 14,136 across three sources |
| Source distribution | 13,204 arXiv papers, 2 GitHub repositories, 930 RSS articles |
| Identity uniqueness | Every source had as many distinct external IDs as indexed rows |
| Provenance completeness | All 14,136 records had a title, canonical URL, external ID, primary category, run ID and source publication/update timestamps |
| Offline aggregate reconciliation | The gold publication counts summed to 14,136 |
| GitHub observations | Four snapshots across two repositories |
| Completed historical window | September 1 through November 1 inclusive, 12,866 observed entries. Repeating the same command fetched zero new pages |
| Keyword search latency | Median 47.0 ms, P95 92.3 ms |

The latency harness issues ten different queries, reads page one with ten results and warms each term once. Timings include the HTTP round trip and response body. The measured run used 100 sequential requests and one persistent client connection.

```sh
uv run python benchmarks/search_latency.py --origin http://127.0.0.1:8000 --rounds 10
```

One historical request at offset 10,000 returned an upstream HTTP 500. The receipt remains in the run history. The revised importer completed the same range by recursively splitting date windows. The observations cover one development session. Sustained availability, concurrent-user latency and the 30-day operations target remain unmeasured.


## Ranked retrieval

The six English questions in `research_retrieval.py` each have one known arXiv target among 13,204 papers with embeddings. Hit@10 counts targets in the first ten positions. MRR@10 averages reciprocal rank, assigning zero to misses.

| Retriever | Hit@10 | MRR@10 | Median request |
| --- | ---: | ---: | ---: |
| Full text | 4/6 | 0.583 | 58.1 ms |
| Semantic | 5/6 | 0.833 | 13.7 ms |
| Hybrid | 5/6 | 0.708 | 60.7 ms |

All three missed the AmphionLive target. This hand-selected known-item check measures retrieval on these questions. A broader relevance and citation-support evaluation remains open.

```sh
uv run python benchmarks/research_retrieval.py --origin http://127.0.0.1:8000
```
