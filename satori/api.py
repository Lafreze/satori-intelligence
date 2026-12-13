from typing import Annotated

import sqlalchemy as sa
from fastapi import FastAPI, HTTPException, Query, Response
from sqlalchemy.dialects.postgresql import insert

from satori import db
from satori.analytics import Analytics, report
from satori.artifact_api import router as artifact_router
from satori.collection import router as collection_router
from satori.experiments import router as experiment_router
from satori.insights import router as insights_router
from satori.leaderboards import router as leaderboard_router
from satori.research_api import router as research_router
from satori.schemas import (
    Bookmark,
    Document,
    DocumentPage,
    Overview,
    Run,
    Snapshot,
    Source,
    Topic,
)
from satori.watch_api import router as watch_router

app = FastAPI(title="Satori Intelligence", version="0.1.0")
app.include_router(collection_router)
app.include_router(research_router)
app.include_router(leaderboard_router)
app.include_router(watch_router)
app.include_router(insights_router)
app.include_router(artifact_router)
app.include_router(experiment_router)
prefix = "/api/v1"
cols = db.documents.c


def bookmark_fields(public_view: bool = False):
    if public_view:
        return (
            sa.false().label("saved"),
            sa.null().label("note"),
            sa.null().label("tags"),
        )
    return (
        db.bookmarks.c.document_id.is_not(None).label("saved"),
        db.bookmarks.c.note,
        db.bookmarks.c.tags,
    )


@app.get(prefix + "/health")
def health() -> dict[str, str]:
    with db.engine().connect() as conn:
        conn.execute(sa.select(cols.id).limit(1))
    return {"status": "ok"}


@app.get(prefix + "/search")
@app.get(prefix + "/documents")
def documents(
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    q: Annotated[str, Query(max_length=200)] = "",
    topic: Annotated[str, Query(max_length=100)] = "",
    source: Source | None = None,
    publisher: Annotated[str, Query(max_length=100)] = "",
    saved: bool = False,
    public_view: bool = False,
) -> DocumentPage:
    if saved and public_view:
        raise HTTPException(403, "Collection is private")
    query = sa.select(db.documents, *bookmark_fields(public_view))
    if not public_view:
        query = query.outerjoin(db.bookmarks)
    if source:
        query = query.where(cols.source == source)
    if publisher:
        query = query.where(cols.source == "rss", cols.authors[1] == publisher)
    if saved:
        query = query.where(db.bookmarks.c.document_id.is_not(None))
    if term := q.strip():
        fields = [cols.title, cols.abstract]
        if saved:
            fields.extend(
                [
                    db.bookmarks.c.note,
                    sa.func.array_to_string(db.bookmarks.c.tags, " ", type_=sa.Text()),
                ]
            )
        query = query.where(
            sa.or_(*(field.icontains(term, autoescape=True) for field in fields))
        )
    if topic:
        query = query.where(cols.primary_topic == topic)
    with db.engine().connect() as conn:
        total = conn.scalar(sa.select(sa.func.count()).select_from(query.subquery()))
        rows = conn.execute(
            query.order_by(
                db.bookmarks.c.saved_at.desc() if saved else cols.updated_at.desc(),
                cols.id.desc(),
            )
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
def document(document_id: int, public_view: bool = False) -> Document:
    with db.engine().connect() as conn:
        row = (
            conn.execute(
                sa.select(db.documents, *bookmark_fields(public_view))
                .outerjoin(db.bookmarks)
                .where(cols.id == document_id)
            )
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Document not found")
    return Document(**row)


@app.get(prefix + "/runs")
def runs(limit: Annotated[int, Query(ge=1, le=100)] = 25) -> list[Run]:
    with db.engine().connect() as conn:
        rows = conn.execute(
            sa.select(db.runs).order_by(db.runs.c.id.desc()).limit(limit)
        ).mappings()
        return [Run(**row) for row in rows]


@app.get(prefix + "/overview")
def overview(source: Source | None = None) -> Overview:
    with db.engine().connect() as conn:
        count = sa.func.count().label("count")
        by_topic = sa.select(cols.primary_topic, count)
        if source:
            by_topic = by_topic.where(cols.source == source)
        sources = dict(
            conn.execute(sa.select(cols.source, count).group_by(cols.source)).all()
        )
        rows = conn.execute(
            by_topic.group_by(cols.primary_topic).order_by(
                count.desc(), cols.primary_topic
            )
        )
        topics = [Topic(name=key, count=n) for key, n in rows]
        latest = (
            conn.execute(sa.select(db.runs).order_by(db.runs.c.id.desc()).limit(1))
            .mappings()
            .first()
        )
    return Overview(
        sources=sources,
        total=sum(t.count for t in topics),
        topics=topics,
        latest_run=Run(**latest) if latest else None,
    )


@app.put(prefix + "/collections/default/items/{document_id}", status_code=204)
def save_document(document_id: int, bookmark: Bookmark | None = None) -> Response:
    with db.engine().begin() as conn:
        if conn.scalar(sa.select(cols.id).where(cols.id == document_id)) is None:
            raise HTTPException(404, "Document not found")
        values = bookmark.model_dump() if bookmark else {}
        stmt = insert(db.bookmarks).values(document_id=document_id, **values)
        if values:
            stmt = stmt.on_conflict_do_update(
                index_elements=["document_id"], set_=values
            )
        else:
            stmt = stmt.on_conflict_do_nothing()
        conn.execute(stmt)
    return Response(status_code=204)


@app.delete(prefix + "/collections/default/items/{document_id}", status_code=204)
def unsave_document(document_id: int) -> Response:
    with db.engine().begin() as conn:
        conn.execute(
            db.bookmarks.delete().where(db.bookmarks.c.document_id == document_id)
        )
    return Response(status_code=204)


@app.get(prefix + "/repositories/{document_id}/snapshots")
def repository_history(
    document_id: int, limit: Annotated[int, Query(ge=1, le=365)] = 30
) -> list[Snapshot]:
    with db.engine().connect() as conn:
        if (
            conn.scalar(sa.select(cols.type).where(cols.id == document_id))
            != "repository"
        ):
            raise HTTPException(404, "Repository not found")
        rows = conn.execute(
            sa.select(db.snapshots, db.runs.c.started_at.label("observed_at"))
            .join_from(db.snapshots, db.runs)
            .where(db.snapshots.c.document_id == document_id)
            .order_by(db.runs.c.started_at.desc(), db.snapshots.c.run_id.desc())
            .limit(limit)
        ).mappings()
        return [Snapshot(**row) for row in rows]


@app.get(prefix + "/analytics")
def analytics(days: Annotated[int, Query(ge=1, le=90)] = 30) -> Analytics:
    return report(db.engine(), days)


@app.get(prefix + "/collection/export")
def export_collection():
    with db.engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                sa.select(
                    cols.id,
                    cols.title,
                    cols.source,
                    cols.canonical_url,
                    cols.version,
                    db.bookmarks.c.saved_at,
                    db.bookmarks.c.note,
                    db.bookmarks.c.tags,
                )
                .select_from(db.bookmarks.join(db.documents))
                .order_by(cols.id)
            ).mappings()
        ]
