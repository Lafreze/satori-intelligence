import argparse
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

import sqlalchemy as sa

from satori import catalog, db
from satori.connectors import arxiv, github, rss
from satori.connectors.http import Payload, fetch
from satori.ingestion import ingest
from satori.schemas import Source


def targets(source: Source | str) -> Iterator[tuple[Source, str]]:
    if source in ("all", "arxiv"):
        yield (
            "arxiv",
            arxiv.query_url(
                os.getenv("ARXIV_QUERY", "cat:cs.AI"),
                int(os.getenv("ARXIV_LIMIT", "25")),
            ),
        )
    if source in ("all", "github"):
        repos = os.getenv(
            "GITHUB_REPOS", "huggingface/transformers,langchain-ai/langgraph"
        )
        for slug in dict.fromkeys(
            value.strip() for value in repos.split(",") if value.strip()
        ):
            yield "github", github.repo_url(slug)
    if source in ("all", "rss"):
        for url in rss.FEEDS:
            yield "rss", url


def collect(engine: sa.Engine, source: Source, url: str) -> int:
    def load() -> bytes | Payload:
        if source == "arxiv":
            return arxiv.fetch(url)
        with engine.connect() as conn:
            prior = conn.execute(
                sa.select(db.raw_objects.c.body, db.runs.c.etag)
                .join_from(
                    db.runs,
                    db.raw_objects,
                    db.runs.c.raw_sha256 == db.raw_objects.c.sha256,
                )
                .where(
                    db.runs.c.source == source,
                    db.runs.c.request_url == url,
                    db.runs.c.status == "completed",
                    db.runs.c.etag.is_not(None),
                )
                .order_by(db.runs.c.id.desc())
                .limit(1)
            ).first()
        return fetch(url, Payload(*prior) if prior else None, github=source == "github")

    return ingest(engine, url, load, source=source)


def replay(engine: sa.Engine, run_id: int) -> int:
    with engine.connect() as conn:
        row = conn.execute(
            sa.select(
                db.runs.c.request_url,
                db.runs.c.source,
                db.runs.c.replay_of,
                db.raw_objects.c.body,
            )
            .join_from(
                db.runs, db.raw_objects, db.runs.c.raw_sha256 == db.raw_objects.c.sha256
            )
            .where(db.runs.c.id == run_id)
        ).first()
    if row is None:
        raise ValueError("Run does not have an archived payload")
    return ingest(
        engine,
        row.request_url,
        lambda: row.body,
        source=row.source,
        replay_of=row.replay_of or run_id,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect research metadata.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--once", action="store_true")
    group.add_argument(
        "--file", type=Path, help="Import an archived source response once"
    )
    group.add_argument("--replay", type=int, help="Reprocess a previous run")
    parser.add_argument("--source", choices=["arxiv", "github", "rss", "all"])
    args = parser.parse_args()
    engine = db.engine()
    if args.file and args.source == "all":
        parser.error("Select one source for a file")
    while True:
        if args.file:
            run_ids = [
                ingest(
                    engine,
                    "file:" + args.file.name,
                    args.file.read_bytes,
                    source=args.source or "arxiv",
                )
            ]
        elif args.replay is not None:
            run_ids = [replay(engine, args.replay)]
        else:
            run_ids = [
                collect(engine, source, url)
                for source, url in targets(args.source or "all")
            ]
        if not args.file and args.replay is None and args.source in (None, "all"):
            catalog.refresh(engine)
        with engine.connect() as conn:
            rows = list(
                conn.execute(
                    sa.select(db.runs.c.id, db.runs.c.source, db.runs.c.status)
                    .where(db.runs.c.id.in_(run_ids))
                    .order_by(db.runs.c.id)
                ).mappings()
            )
        for row in rows:
            print(json.dumps(dict(row)), flush=True)
        if args.once or args.file or args.replay is not None:
            raise SystemExit(
                0 if rows and all(r["status"] == "completed" for r in rows) else 1
            )
        time.sleep(max(60, int(os.getenv("POLL_SECONDS", "86400"))))


if __name__ == "__main__":
    main()
