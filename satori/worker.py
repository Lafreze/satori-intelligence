import argparse
import json
import os
from collections.abc import Iterator
from pathlib import Path

import sqlalchemy as sa

from satori import catalog, collection, db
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


def receipts(engine, run_ids):
    c = db.runs.c
    with engine.connect() as conn:
        rows = (
            conn.execute(
                sa.select(c.id, c.source, c.status, c.applied, c.unchanged)
                .where(c.id.in_(run_ids))
                .order_by(c.id)
            )
            .mappings()
            .all()
        )
    for row in rows:
        print(json.dumps(dict(row)), flush=True)
    return rows


def collect_all(engine):
    run_ids = [collect(engine, source, url) for source, url in targets("all")]
    catalog.refresh(engine)
    return receipts(engine, run_ids)


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect research metadata.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--due", action="store_true", help="Process queued or scheduled collection only"
    )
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
    if args.due and args.source:
        parser.error("Scheduled collection includes all sources")
    if args.file:
        rows = receipts(
            engine,
            [
                ingest(
                    engine,
                    "file:" + args.file.name,
                    args.file.read_bytes,
                    source=args.source or "arxiv",
                )
            ],
        )
    elif args.replay is not None:
        rows = receipts(engine, [replay(engine, args.replay)])
    elif args.source not in (None, "all"):
        rows = receipts(
            engine,
            [collect(engine, source, url) for source, url in targets(args.source)],
        )
    elif args.once:
        rows = collect_all(engine)
    else:
        collection.run_due(engine, collect_all)
        return
    raise SystemExit(0 if rows and all(r["status"] == "completed" for r in rows) else 1)


if __name__ == "__main__":
    main()
