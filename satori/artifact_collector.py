"""Backfill archived records and check a bounded set of public artifact registries."""

import base64
import hashlib
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx
import sqlalchemy as sa

from satori import artifacts as a
from satori import db
from satori.db import archive

log = logging.getLogger(__name__)


def backfill(engine):
    d, r, i = db.documents.c, db.runs.c, db.artifact_inputs.c
    key = "doc:" + sa.cast(d.id, sa.Text)
    while True:
        with engine.begin() as conn:
            rows = conn.execute(
                sa.select(db.documents, r.raw_sha256)
                .join_from(db.documents, db.runs, r.id == d.run_id)
                .outerjoin(db.artifact_inputs, i.key == key)
                .where(
                    sa.or_(
                        d.source.in_(["arxiv", "github"]),
                        sa.and_(
                            d.source == "rss",
                            d.abstract.op("~*")(
                                r"arxiv|github\.com|huggingface\.co/(datasets/|[^/ ]+/)"
                            ),
                        ),
                    ),
                    sa.or_(
                        i.stamp.is_(None),
                        i.stamp < a.document_stamp(sa.cast(d.run_id, sa.BigInteger)),
                    ),
                )
                .order_by(d.id)
                .limit(250)
            ).all()
            for row in rows:
                a.sync_document(conn, row, row.id, row.run_id, row.raw_sha256)
        if len(rows) < 250:
            break
    with engine.begin() as conn:
        s = db.model_snapshots.c
        rows = conn.execute(
            sa.select(db.model_snapshots, db.raw_objects.c.body)
            .join_from(
                db.model_snapshots,
                db.raw_objects,
                s.checksum == db.raw_objects.c.sha256,
            )
            .distinct(s.model_id)
            .order_by(s.model_id, s.updated_at.desc(), s.observed_at.desc())
        )
        for row in rows:
            node = a.hub_node("model", row.model_id)
            if node:
                a.sync_card(conn, node, json.loads(row.body), row.checksum)


def import_archived_releases(engine):
    signals = db.repo_signals.c
    with engine.begin() as conn:
        rows = conn.execute(
            sa.select(
                db.documents.c.canonical_url,
                signals.observed_at,
                signals.checksum,
                db.raw_objects.c.body,
            )
            .select_from(
                db.repo_signals.join(
                    db.documents, db.documents.c.id == signals.document_id
                ).join(db.raw_objects, db.raw_objects.c.sha256 == signals.checksum)
            )
            .where(signals.kind == "Releases")
        )
        for row in rows:
            repo = a.linked_url(row.canonical_url)
            if repo and repo.kind == "repository":
                record_release(
                    conn, repo, json.loads(row.body), row.observed_at, row.checksum
                )


def record_release(conn, repo, item, observed, checksum=None):
    if item.get("draft") or not item.get("published_at") or not item.get("tag_name"):
        return
    url = item.get("html_url", "")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or not parsed.path.lower().startswith(
            urlsplit(repo.url).path.lower() + "/releases/tag/"
        )
    ):
        return
    date = datetime.fromisoformat(item["published_at"])
    release = a.Node(url, "release", item["tag_name"])
    edges = [a.Edge(repo, "Published release", release, "tag_name", item["tag_name"])]
    edges += a.extract(release, item.get("body") or "", "release.body")
    digest = checksum or archive(
        conn, json.dumps(item, sort_keys=True, ensure_ascii=False).encode()
    )
    a.reconcile(
        conn,
        "github-release:" + str(int(item["id"])),
        int(observed.timestamp() * 1_000_000),
        digest,
        url,
        item["tag_name"],
        date,
        edges,
        release,
    )


def candidates(kind, limit, now):
    n, links = db.artifact_nodes.c, db.artifact_links.c
    parent = db.artifact_nodes.alias("parent")
    follows = sa.exists(
        sa.select(1)
        .select_from(
            db.watch_seen.join(db.watches, db.watches.c.id == db.watch_seen.c.watch_id)
        )
        .where(db.watch_seen.c.document_id == n.document_id, db.watches.c.active)
    )
    followed_repo = sa.exists(
        sa.select(1)
        .select_from(
            db.artifact_links.join(parent, parent.c.url == links.subject)
            .join(db.watch_seen, db.watch_seen.c.document_id == parent.c.document_id)
            .join(db.watches, db.watches.c.id == db.watch_seen.c.watch_id)
        )
        .where(
            links.object == n.url,
            links.relation == "Code available at",
            db.watches.c.active,
        )
    )
    query = sa.select(db.artifact_nodes).where(
        n.kind == kind,
        sa.or_(n.polled_at.is_(None), n.polled_at < now - timedelta(hours=18)),
    )
    if kind == "repository":
        query = query.where(
            sa.exists(
                sa.select(1).where(
                    links.object == n.url, links.relation == "Code available at"
                )
            )
            | n.document_id.is_not(None)
        ).order_by(followed_repo.desc())
    if kind == "paper":
        query = query.order_by(
            follows.desc(),
            n.polled_at.asc().nulls_first(),
            sa.exists(sa.select(1).where(links.subject == n.url)).desc(),
        )
    return query.order_by(n.polled_at.asc().nulls_first(), n.url).limit(limit)


def paper_page(conn, node, data, body, now):
    identifier = node.url.rsplit("/abs/", 1)[-1]
    if data.get("id") != identifier:
        return
    edges = []
    repo = data.get("githubRepo")
    if (
        isinstance(repo, str)
        and (target := a.linked_url(repo))
        and target.kind == "repository"
    ):
        edges.append(a.Edge(node, "Code available at", target, "githubRepo", repo))
    for key, kind in [("linkedModels", "model"), ("linkedDatasets", "dataset")]:
        for item in data.get(key) or []:
            if not isinstance(item, dict) or item.get("private"):
                continue
            slug = item.get("id")
            if target := a.hub_node(kind, slug):
                edges.append(
                    a.Edge(node, "Hub links " + kind, target, key + "[].id", slug)
                )
    a.reconcile(
        conn,
        "paper-page:" + identifier,
        int(now.timestamp() * 1e6),
        archive(conn, body),
        "https://huggingface.co/api/papers/" + identifier,
        "registry snapshot",
        now,
        edges,
        node,
    )


def readme(engine, client, repo, now):
    url = "https://api.github.com/repos/" + repo.url.split("github.com/")[1] + "/readme"
    response = client.get(url)
    if not response.is_success:
        return
    data = response.json()
    if data.get("encoding") != "base64" or data.get("size", 0) > 512000:
        return
    blob = base64.b64decode(data["content"])
    digest = hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest()
    if digest != data.get("sha"):
        return
    content = blob.decode("utf-8", errors="replace")
    edges = a.extract(repo, content, data["path"])
    with engine.begin() as conn:
        a.reconcile(
            conn,
            "readme:" + repo.url,
            int(now.timestamp() * 1e6),
            archive(conn, blob),
            url.removesuffix("/readme") + "/git/blobs/" + digest,
            digest,
            now,
            edges,
            repo,
        )


def poll(engine, client, kind, limit=8):
    now = datetime.now(UTC)
    with engine.connect() as conn:
        nodes = conn.execute(candidates(kind, limit, now)).all()
    for row in nodes:
        node = a.Node(row.url, row.kind, row.label)
        try:
            if kind == "repository":
                endpoint = (
                    "https://api.github.com/repos/"
                    + urlsplit(row.url).path.strip("/")
                    + "/releases"
                )
                response = client.get(endpoint, params={"per_page": 100})
            elif kind == "paper":
                endpoint = (
                    "https://huggingface.co/api/papers/" + row.url.split("/abs/")[1]
                )
                response = client.get(endpoint)
            else:
                path = urlsplit(row.url).path.strip("/")
                endpoint = "https://huggingface.co/api/" + (
                    path if kind == "dataset" else "models/" + path
                )
                response = client.get(endpoint)
            if response.status_code in (403, 429):
                break
            if response.status_code not in (404, 410):
                response.raise_for_status()
            with engine.begin() as conn:
                if response.is_success:
                    data = response.json()
                    if kind == "repository":
                        for item in data:
                            record_release(conn, node, item, now)
                    elif kind == "paper":
                        paper_page(conn, node, data, response.content, now)
                    elif (
                        not data.get("private")
                        and data.get("id") == node.label
                        and re.fullmatch(r"[a-f0-9]{40}", data.get("sha", ""))
                    ):
                        a.sync_card(conn, node, data, archive(conn, response.content))
                conn.execute(
                    db.artifact_nodes.update()
                    .where(db.artifact_nodes.c.url == row.url)
                    .values(polled_at=now)
                )
            if kind == "repository" and response.is_success:
                readme(engine, client, node, now)
        except (ValueError, KeyError, httpx.HTTPError) as exc:
            log.warning(
                "Artifact metadata deferred: %s (%s)", row.url, type(exc).__name__
            )


def refresh(engine, client):
    backfill(engine)
    import_archived_releases(engine)
    for kind in ("paper", "repository", "model", "dataset"):
        poll(engine, client, kind)
