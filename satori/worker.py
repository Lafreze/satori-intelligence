import argparse
import json
import os
import time
from pathlib import Path

import sqlalchemy as sa

from satori import db
from satori.connectors import arxiv
from satori.ingestion import ingest


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect arXiv descriptive metadata.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--once", action="store_true")
    group.add_argument(
        "--file", type=Path, help="Import an archived Atom response once"
    )
    group.add_argument(
        "--replay", type=int, help="Reprocess the payload of a previous run"
    )
    args = parser.parse_args()
    engine = db.engine()
    url = arxiv.query_url(
        os.getenv("ARXIV_QUERY", "cat:cs.AI"), int(os.getenv("ARXIV_LIMIT", "25"))
    )

    def load() -> bytes:
        return arxiv.fetch(url)

    if args.file:
        url = "file:" + args.file.name
        load = args.file.read_bytes
    if args.replay is not None:
        with engine.connect() as conn:
            row = conn.execute(
                sa.select(db.runs.c.request_url, db.raw_objects.c.body)
                .join_from(
                    db.runs,
                    db.raw_objects,
                    db.runs.c.raw_sha256 == db.raw_objects.c.sha256,
                )
                .where(db.runs.c.id == args.replay)
            ).first()
        if row is None:
            parser.error("Run does not have an archived payload")
        url, payload = row

        def load() -> bytes:
            return payload

    while True:
        run_id = ingest(engine, url, load)
        with engine.connect() as conn:
            status = conn.scalar(
                sa.select(db.runs.c.status).where(db.runs.c.id == run_id)
            )
        print(json.dumps({"run_id": run_id, "status": status}), flush=True)
        if args.once or args.file or args.replay is not None:
            raise SystemExit(0 if status == "completed" else 1)
        time.sleep(max(60, int(os.getenv("POLL_SECONDS", "86400"))))


if __name__ == "__main__":
    main()
