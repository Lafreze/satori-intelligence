"""Internal read surface for the public artifact graph."""

from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query

from satori import db
from satori.artifact_events import receipt

router = APIRouter(prefix="/api/v1/artifacts")
Kind = Literal["paper", "repository", "model", "dataset", "release", "article"]
n, links = db.artifact_nodes.c, db.artifact_links.c


@router.get("")
def browse(
    q: Annotated[str, Query(max_length=200)] = "",
    kind: Kind | None = None,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
):
    endpoints = sa.union_all(
        sa.select(links.subject.label("url")), sa.select(links.object.label("url"))
    ).subquery()
    counts = (
        sa.select(endpoints.c.url, sa.func.count().label("links"))
        .group_by(endpoints.c.url)
        .subquery()
    )
    query = sa.select(
        n.url,
        n.kind,
        n.label,
        n.document_id,
        counts.c.links,
        sa.func.count().over().label("total"),
    ).join_from(db.artifact_nodes, counts, n.url == counts.c.url)
    if kind:
        query = query.where(n.kind == kind)
    if q.strip():
        query = query.where(
            sa.or_(
                n.label.icontains(q.strip(), autoescape=True),
                n.url.icontains(q.strip(), autoescape=True),
            )
        )
    with db.engine().connect() as conn:
        rows = (
            conn.execute(
                query.order_by(counts.c.links.desc(), n.url)
                .limit(12)
                .offset((page - 1) * 12)
            )
            .mappings()
            .all()
        )
        if page > 1 and not rows:
            raise HTTPException(404, "Page not found")
        return dict(items=[dict(r) for r in rows], total=rows[0].total if rows else 0)


@router.get("/node")
def node(
    url: Annotated[str | None, Query(max_length=1000)] = None,
    document_id: Annotated[int | None, Query(ge=1)] = None,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
):
    if bool(url) == bool(document_id):
        raise HTTPException(422, "Choose one node")
    with (
        db.engine()
        .connect()
        .execution_options(isolation_level="REPEATABLE READ") as conn
    ):
        focus = conn.execute(
            sa.select(db.artifact_nodes).where(
                n.url == url if url else n.document_id == document_id
            )
        ).first()
        if not focus:
            if document_id:
                return dict(node=None, total=0, edges=[])
            raise HTTPException(404, "Artifact not found")
        target = sa.case(
            (links.subject == focus.url, links.object), else_=links.subject
        )
        edges = conn.execute(
            sa.select(
                db.artifact_links,
                n.url,
                n.label,
                n.kind,
                n.document_id,
                sa.func.count().over().label("total"),
            )
            .join_from(db.artifact_links, db.artifact_nodes, n.url == target)
            .where(sa.or_(links.subject == focus.url, links.object == focus.url))
            .order_by(links.relation, links.source_date.desc(), links.id)
            .limit(12)
            .offset((page - 1) * 12)
        ).all()
        if page > 1 and not edges:
            raise HTTPException(404, "Page not found")
        return dict(
            node=dict(
                url=focus.url,
                kind=focus.kind,
                label=focus.label,
                document_id=focus.document_id,
            ),
            total=edges[0].total if edges else 0,
            edges=[
                dict(
                    id=r.id,
                    outgoing=r.subject == focus.url,
                    peer=dict(
                        url=r.url, kind=r.kind, label=r.label, document_id=r.document_id
                    ),
                    evidence=receipt(r._mapping),
                )
                for r in edges
            ],
        )
