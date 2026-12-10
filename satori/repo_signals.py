"""Capture the latest publicly observable release, pull request and CI run."""

import os
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from satori import db
from satori.connectors.github import repo_url


def observe(engine, client, archive):
    with engine.connect() as conn:
        repos = conn.execute(
            sa.select(db.documents.c.id, db.documents.c.title).where(
                db.documents.c.source == "github"
            )
        ).all()
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.getenv("SATORI_GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    for doc_id, slug in repos:
        base = repo_url(slug)
        for kind, path in [
            ("Releases", "releases/latest"),
            ("Pull requests", "pulls?state=all&sort=updated&per_page=1"),
            ("CI runs", "actions/runs?per_page=1"),
        ]:
            try:
                response = client.get(base + "/" + path, headers=headers)
                if response.status_code == 404 and kind == "Releases":
                    item = {}
                else:
                    response.raise_for_status()
                    data = response.json()
                    if kind == "Releases":
                        item = data
                    else:
                        items = (
                            data if kind == "Pull requests" else data["workflow_runs"]
                        )
                        item = items[0] if items else {}
                info = {}
                if item:
                    url = item["html_url"]
                    if urlsplit(url).netloc != "github.com" or not url.startswith(
                        "https://github.com/"
                    ):
                        raise ValueError("Unexpected GitHub URL")
                    info = dict(
                        title=item.get("tag_name")
                        or item.get("title")
                        or item.get("name"),
                        url=url,
                        date=item.get("published_at") or item.get("updated_at"),
                        status=item.get("conclusion")
                        or item.get("status")
                        or item.get("state"),
                    )
                with engine.begin() as conn:
                    values = dict(
                        document_id=doc_id,
                        kind=kind,
                        observed_at=datetime.now(UTC),
                        checksum=archive(conn, response.content),
                        info=info,
                    )
                    conn.execute(
                        insert(db.repo_signals)
                        .values(**values)
                        .on_conflict_do_update(
                            index_elements=["document_id", "kind"], set_=values
                        )
                    )
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                import logging

                logging.warning(
                    "GitHub observation deferred: %s %s (%s)",
                    slug,
                    kind,
                    type(exc).__name__,
                )
                if isinstance(
                    exc, httpx.HTTPStatusError
                ) and exc.response.status_code in (403, 429):
                    return
