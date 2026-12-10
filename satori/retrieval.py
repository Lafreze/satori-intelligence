"""Fuse a full-text ranking and a local embedding ranking over the same scope."""

import re
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

import numpy as np
import sqlalchemy as sa
from pydantic import BaseModel, Field, model_validator

from satori import db
from satori.embeddings import MODEL, encoder
from satori.query_terms import expand
from satori.schemas import Document, Source

RRF_K = 60
POOL = 50
MIN_SIMILARITY = 0.45
Mode = Literal["hybrid", "lexical", "semantic"]


class Scope(BaseModel):
    source: Source | None = None
    topic: str = Field(default="", max_length=100)
    since: date | None = None
    until: date | None = None

    @model_validator(mode="after")
    def date_order(self):
        if self.since and self.until and self.since > self.until:
            raise ValueError("Start date must precede end date")
        return self


class Hit(BaseModel):
    document: Document
    checksum: str
    lexical_rank: int | None
    semantic_rank: int | None
    similarity: float | None
    score: float


class Ranking(BaseModel):
    mode: Mode
    model: str
    eligible: int
    indexed: int
    hits: list[Hit]


def rank(
    engine: sa.Engine,
    question: str,
    scope: Scope,
    limit: int,
    mode: Mode = "hybrid",
    public_view: bool = False,
) -> Ranking:
    question = expand(question)
    d, e = db.documents.c, db.embeddings.c
    conditions = []
    if scope.source:
        conditions.append(d.source == scope.source)
    if scope.topic:
        conditions.append(d.primary_topic == scope.topic)
    if scope.since:
        conditions.append(
            d.published_at >= datetime.combine(scope.since, time.min, UTC)
        )
    if scope.until and scope.until < date.max:
        conditions.append(
            d.published_at
            < datetime.combine(scope.until + timedelta(days=1), time.min, UTC)
        )
    joined = db.documents.join(
        db.embeddings,
        sa.and_(e.document_id == d.id, e.run_id == d.run_id, e.model == MODEL),
    )
    lex: dict[int, int] = {}
    semantic: dict[int, int] = {}
    similarities: dict[int, float] = {}
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        eligible = conn.scalar(
            sa.select(sa.func.count()).select_from(db.documents).where(*conditions)
        )
        indexed = conn.scalar(
            sa.select(sa.func.count()).select_from(joined).where(*conditions)
        )
        tokens = list(dict.fromkeys(re.findall(r"[^\W_]+", question.lower())))[:64]
        if tokens and mode != "semantic":
            query = sa.func.websearch_to_tsquery(
                sa.literal_column("'english'::regconfig"), " OR ".join(tokens)
            )
            relevance = sa.func.ts_rank_cd(d.search_vector, query)
            ids = conn.scalars(
                sa.select(d.id)
                .where(*conditions, d.search_vector.op("@@")(query))
                .order_by(relevance.desc(), d.id)
                .limit(POOL)
            )
            lex = {doc_id: i for i, doc_id in enumerate(ids, 1)}
        if tokens and indexed and mode != "lexical":
            vector = encoder().encode([question])[0]
            if np.linalg.norm(vector) > 0:
                distance = e.embedding.cosine_distance(vector)
                rows = conn.execute(
                    sa.select(d.id, distance.label("distance"))
                    .select_from(joined)
                    .where(*conditions, distance <= 1 - MIN_SIMILARITY)
                    .order_by(distance, d.id)
                    .limit(POOL)
                )
                for i, row in enumerate(rows, 1):
                    semantic[row.id] = i
                    similarities[row.id] = 1 - row.distance
        scores = {
            key: sum(
                1 / (RRF_K + ranks[key]) for ranks in (lex, semantic) if key in ranks
            )
            for key in lex.keys() | semantic.keys()
        }
        order = sorted(scores, key=lambda key: (-scores[key], key))[:limit]
        rows = conn.execute(
            sa.select(
                db.documents,
                db.runs.c.raw_sha256.label("checksum"),
                (
                    sa.false()
                    if public_view
                    else db.bookmarks.c.document_id.is_not(None)
                ).label("saved"),
            )
            .join_from(db.documents, db.runs, d.run_id == db.runs.c.id)
            .outerjoin(db.bookmarks, db.bookmarks.c.document_id == d.id)
            .where(d.id.in_(order))
        ).mappings()
        by_id = {r["id"]: r for r in rows}
        return Ranking(
            mode=mode,
            model=MODEL,
            eligible=eligible,
            indexed=indexed,
            hits=[
                Hit(
                    document=Document(**by_id[key]),
                    checksum=by_id[key]["checksum"],
                    lexical_rank=lex.get(key),
                    semantic_rank=semantic.get(key),
                    similarity=similarities.get(key),
                    score=scores[key],
                )
                for key in order
            ],
        )
