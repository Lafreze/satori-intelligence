from typing import Annotated

import sqlalchemy as sa
from fastapi import FastAPI, HTTPException, Query

from satori import db
from satori.schemas import Document, DocumentPage, Overview, Run, Topic

app = FastAPI(title="Satori Intelligence", version="0.1.0")
prefix = "/api/v1"
cols = db.documents.c


@app.get(prefix + "/health")
def health() -> dict[str, str]:
    with db.engine().connect() as conn:
        conn.execute(sa.select(cols.id).limit(1))
    return {"status": "ok"}


@app.get(prefix + "/documents")
def documents(
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    q: Annotated[str, Query(max_length=200)] = "",
    topic: Annotated[str, Query(max_length=100)] = "",
) -> DocumentPage:
    query = sa.select(db.documents)
    if term := q.strip():
        query = query.where(
            sa.or_(
                cols.title.icontains(term, autoescape=True),
                cols.abstract.icontains(term, autoescape=True),
            )
        )
    if topic:
        query = query.where(cols.primary_topic == topic)
    with db.engine().connect() as conn:
        total = conn.scalar(sa.select(sa.func.count()).select_from(query.subquery()))
        rows = conn.execute(
            query.order_by(cols.updated_at.desc(), cols.id.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        ).mappings()
        return DocumentPage(
            total=total,
            page=page,
            page_size=page_size,
            items=[Document(**r) for r in rows],
        )


@app.get(prefix + "/documents/{document_id}")
def document(document_id: int) -> Document:
    with db.engine().connect() as conn:
        row = (
            conn.execute(sa.select(db.documents).where(cols.id == document_id))
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Paper not found")
    return Document(**row)


@app.get(prefix + "/runs")
def runs(limit: Annotated[int, Query(ge=1, le=100)] = 25) -> list[Run]:
    with db.engine().connect() as conn:
        rows = conn.execute(
            sa.select(db.runs).order_by(db.runs.c.id.desc()).limit(limit)
        ).mappings()
        return [Run(**row) for row in rows]


@app.get(prefix + "/overview")
def overview() -> Overview:
    with db.engine().connect() as conn:
        count = sa.func.count().label("count")
        rows = conn.execute(
            sa.select(cols.primary_topic, count)
            .group_by(cols.primary_topic)
            .order_by(count.desc(), cols.primary_topic)
        )
        topics = [Topic(name=key, count=n) for key, n in rows]
        latest = (
            conn.execute(sa.select(db.runs).order_by(db.runs.c.id.desc()).limit(1))
            .mappings()
            .first()
        )
    return Overview(
        total=sum(t.count for t in topics),
        topics=topics,
        latest_run=Run(**latest) if latest else None,
    )
