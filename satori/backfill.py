"""Resume a closed submission-date window using archived page receipts."""

import argparse
import json
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

import sqlalchemy as sa
from defusedxml.ElementTree import fromstring

from satori import db
from satori.worker import collect

OS = "{http://a9.com/-/spec/opensearch/1.1/}"


def backfill(
    engine: sa.Engine, query: str, since: date, until: date, size: int, max_pages: int
) -> dict[str, int | bool]:
    if until < since or until >= datetime.now(UTC).date():
        raise ValueError("Use an ordered UTC date range ending before today")
    if not 1 <= size <= 1000 or max_pages < 1:
        raise ValueError("Positive page budget and page size 1–1000 required")
    windows = [(since, until)]
    fetched = consumed = 0
    while windows:
        lower, upper = windows.pop()
        window = (
            f"({query}) AND submittedDate:[{lower:%Y%m%d}0000 TO {upper:%Y%m%d}2359]"
        )
        offset = 0
        while True:
            url = "https://export.arxiv.org/api/query?" + urlencode(
                {
                    "search_query": window,
                    "start": offset,
                    "max_results": size,
                    "sortBy": "submittedDate",
                    "sortOrder": "ascending",
                }
            )
            receipt = (
                sa.select(db.runs.c.applied, db.runs.c.unchanged, db.raw_objects.c.body)
                .join_from(
                    db.runs,
                    db.raw_objects,
                    db.runs.c.raw_sha256 == db.raw_objects.c.sha256,
                )
                .where(
                    db.runs.c.request_url == url,
                    db.runs.c.status == "completed",
                    db.runs.c.replay_of.is_(None),
                )
                .order_by(db.runs.c.id.desc())
                .limit(1)
            )
            with engine.connect() as conn:
                row = conn.execute(receipt).first()
            if row is None:
                if fetched >= max_pages:
                    return {
                        "complete": False,
                        "next_offset": consumed + offset,
                        "pages_fetched": fetched,
                    }
                run_id = collect(engine, "arxiv", url)
                with engine.connect() as conn:
                    row = conn.execute(receipt.where(db.runs.c.id == run_id)).first()
                if row is None:
                    raise RuntimeError(
                        f"Backfill stopped at offset {offset}. Inspect run {run_id}."
                    )
                fetched += 1
            root = fromstring(row.body, forbid_dtd=True)
            total = int(root.findtext(OS + "totalResults", "-1"))
            start = int(root.findtext(OS + "startIndex", "-1"))
            count = row.applied + row.unchanged
            if start != offset or total < 0 or (count == 0 and offset < total):
                raise ValueError(f"Unexpected arXiv paging metadata at offset {offset}")
            # Deep offsets can fail upstream. Split large windows into disjoint UTC days.
            if total > 10000:
                if lower == upper:
                    raise ValueError(
                        "Over 10,000 results in a single day. Narrow the search query."
                    )
                middle = lower + (upper - lower) // 2
                windows.extend([(middle + timedelta(days=1), upper), (lower, middle)])
                break
            offset += count
            if offset >= total:
                consumed += offset
                break
    return {"complete": True, "next_offset": consumed, "pages_fetched": fetched}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", type=date.fromisoformat, required=True)
    parser.add_argument("--until", type=date.fromisoformat, required=True)
    parser.add_argument("--query", default="cat:cs.AI")
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=10)
    args = parser.parse_args()
    print(
        json.dumps(
            backfill(
                db.engine(),
                args.query,
                args.since,
                args.until,
                args.page_size,
                args.max_pages,
            )
        )
    )


if __name__ == "__main__":
    main()
