"""Technology signals and navigable relationships derived from public source records."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query

from satori import db
from satori.schemas import Source

router = APIRouter(prefix="/api/v1/insights")
d, m, t = db.documents.c, db.mentions.c, db.technologies.c


def boundaries(days: int, today: date):
    end = datetime.combine(today, time.min, UTC)
    return end - timedelta(days=days * 2), end - timedelta(days=days), end


def trend_data(engine: sa.Engine, days: int, source: Source | None, today: date):
    start, middle, end = boundaries(days, today)
    filters = [d.published_at >= start, d.published_at < end]
    if source:
        filters.append(d.source == source)
    day = sa.cast(sa.func.timezone("UTC", d.published_at), sa.Date).label("day")
    daily = [0] * (days * 2)
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        topics = {
            row.slug: {
                "slug": row.slug,
                "label": row.label,
                "series": [0] * (days * 2),
                "sources": {},
            }
            for row in conn.execute(sa.select(t.slug, t.label))
        }
        for row in conn.execute(
            sa.select(day, sa.func.count().label("n")).where(*filters).group_by(day)
        ):
            daily[(row.day - start.date()).days] = row.n
        rows = conn.execute(
            sa.select(day, m.topic, d.source, sa.func.count().label("n"))
            .select_from(db.mentions.join(db.documents))
            .where(*filters)
            .group_by(day, m.topic, d.source)
        )
        for row in rows:
            index = (row.day - start.date()).days
            topic = topics[row.topic]
            topic["series"][index] += row.n
            if index >= days:
                topic["sources"][row.source] = (
                    topic["sources"].get(row.source, 0) + row.n
                )
        publishers = []
        if source in (None, "rss"):
            publishers = [
                dict(row)
                for row in conn.execute(
                    sa.select(
                        d.authors[sa.literal_column("1")].label("publisher"),
                        m.topic,
                        sa.func.count()
                        .filter(d.published_at >= middle)
                        .label("current"),
                        sa.func.count()
                        .filter(d.published_at < middle)
                        .label("previous"),
                    )
                    .select_from(db.mentions.join(db.documents))
                    .where(*filters, d.source == "rss")
                    .group_by(d.authors[sa.literal_column("1")], m.topic)
                    .order_by(d.authors[sa.literal_column("1")])
                ).mappings()
            ]
        repositories = (
            repo_activity(conn, middle, end) if source in (None, "github") else []
        )

    current, previous = sum(daily[days:]), sum(daily[:days])
    for topic in topics.values():
        topic["current"] = sum(topic["series"][days:])
        topic["previous"] = sum(topic["series"][:days])
        topic["share_change"] = (
            round(100 * (topic["current"] / current - topic["previous"] / previous), 2)
            if current and previous
            else None
        )
    return {
        "start": start.date(),
        "since": middle.date(),
        "until": today - timedelta(days=1),
        "current": current,
        "previous": previous,
        "topics": sorted(
            topics.values(), key=lambda x: (-x["current"], -x["previous"], x["slug"])
        ),
        "repositories": repositories,
        "publishers": publishers,
    }


def repo_activity(conn, start, end):
    s, r = db.snapshots.c, db.runs.c
    rows = conn.execute(
        sa.select(s.document_id, d.title, r.started_at, s.stars)
        .select_from(db.snapshots.join(db.documents).join(db.runs, r.id == s.run_id))
        .where(r.started_at >= start, r.started_at < end)
        .order_by(s.document_id, r.started_at, r.id)
    )
    repos = {}
    for row in rows:
        item = repos.setdefault(
            row.document_id,
            {
                "id": row.document_id,
                "title": row.title,
                "first_at": row.started_at.astimezone(UTC),
                "first_stars": row.stars,
                "observations": 0,
            },
        )
        item.update(
            last_at=row.started_at.astimezone(UTC),
            last_stars=row.stars,
            observations=item["observations"] + 1,
        )
    return sorted(repos.values(), key=lambda x: (-x["last_stars"], x["title"]))[:10]


@router.get("/trends")
def trends(days: Annotated[int, Query(ge=7, le=90)] = 30, source: Source | None = None):
    if days not in (7, 30, 90):
        raise HTTPException(422, "Choose 7, 30 or 90 days")
    return trend_data(db.engine(), days, source, datetime.now(UTC).date())


def excerpt(row, field, match):
    if field not in ("title", "abstract"):
        return match
    text = getattr(row, field)
    i = text.index(match)
    a, b = max(0, i - 75), min(len(text), i + len(match) + 95)
    return ("…" if a else "") + text[a:b] + ("…" if b < len(text) else "")


def document_ref(row):
    return {
        "id": row.id,
        "title": row.title,
        "source": row.source,
        "url": row.canonical_url,
        "run_id": row.run_id,
        "checksum": row.raw_sha256,
        "version": row.version,
    }


def record_query():
    return sa.select(
        d.id,
        d.title,
        d.abstract,
        d.authors,
        d.topics,
        d.source,
        d.canonical_url,
        d.version,
        d.run_id,
        db.runs.c.raw_sha256,
    ).join_from(db.documents, db.runs, db.runs.c.id == d.run_id)


@router.get("/graph")
def graph(
    topic: Annotated[str | None, Query(max_length=80)] = None,
    document_id: Annotated[int | None, Query(gt=0)] = None,
    days: Annotated[int | None, Query(ge=7, le=90)] = None,
    source: Source | None = None,
    period: Literal["current", "previous"] = "current",
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
):
    if (document_id and topic) or (days is not None and days not in (7, 30, 90)):
        raise HTTPException(422, "Choose one focus and a supported period")
    with (
        db.engine()
        .connect()
        .execution_options(isolation_level="REPEATABLE READ") as conn
    ):
        choices = [
            dict(row)
            for row in conn.execute(
                sa.select(t.slug, t.label, sa.func.count(m.document_id).label("count"))
                .select_from(db.technologies.outerjoin(db.mentions))
                .group_by(t.slug, t.label)
                .order_by(sa.func.count(m.document_id).desc(), t.slug)
            ).mappings()
        ]
        if document_id:
            doc = conn.execute(record_query().where(d.id == document_id)).first()
            if not doc:
                raise HTTPException(404, "Record not found")
            ref = document_ref(doc)
            edges = citation_edges(conn, doc, ref) if doc.source == "arxiv" else []
            for row in conn.execute(
                sa.select(t.slug, t.label, m.field, m.matched_text)
                .select_from(db.mentions.join(db.technologies))
                .where(m.document_id == doc.id)
                .order_by(t.slug)
            ):
                edges.append(
                    {
                        "kind": "technology",
                        "label": row.label,
                        "topic": row.slug,
                        "relation": "MENTIONS",
                        "field": row.field,
                        "quote": excerpt(doc, row.field, row.matched_text),
                        "record": ref,
                    }
                )
            for category in dict.fromkeys(doc.topics):
                edges.append(
                    {
                        "kind": "category",
                        "label": category,
                        "relation": "CLASSIFIED_AS",
                        "field": "topics",
                        "quote": category,
                        "record": ref,
                    }
                )
            for author in dict.fromkeys(doc.authors):
                kind, relation = {
                    "arxiv": ("author", "AUTHORED_BY"),
                    "github": ("owner", "OWNED_BY"),
                    "rss": ("publisher", "PUBLISHED_BY"),
                }[doc.source]
                edges.append(
                    {
                        "kind": kind,
                        "label": author,
                        "relation": relation,
                        "field": "authors",
                        "quote": author,
                        "record": ref,
                    }
                )
            return {
                "focus": {"kind": doc.source, "label": doc.title},
                "choices": choices,
                "total": len(edges),
                "edges": edges,
            }
        slug = topic if topic is not None else choices[0]["slug"]
        choice = next((item for item in choices if item["slug"] == slug), None)
        if choice is None:
            raise HTTPException(404, "Technology not found")
        filters = [m.topic == slug]
        if days:
            start, middle, end = boundaries(days, datetime.now(UTC).date())
            a, b = (middle, end) if period == "current" else (start, middle)
            filters.extend([d.published_at >= a, d.published_at < b])
        if source:
            filters.append(d.source == source)
        # Interleave sources so a high-volume feed cannot occupy every preview slot.
        pos = (
            sa.func.row_number()
            .over(partition_by=d.source, order_by=(d.published_at.desc(), d.id))
            .label("position")
        )
        records = conn.execute(
            record_query()
            .add_columns(
                m.field, m.matched_text, sa.func.count().over().label("total"), pos
            )
            .join(db.mentions, m.document_id == d.id)
            .where(*filters)
            .order_by(pos, d.published_at.desc(), d.id)
            .offset((page - 1) * 4)
            .limit(4)
        ).all()
        if page > 1 and not records:
            raise HTTPException(404, "Page not found")
        edges = [
            {
                "kind": row.source,
                "label": row.title,
                "relation": "MENTIONED_IN",
                "field": row.field,
                "quote": excerpt(row, row.field, row.matched_text),
                "record": document_ref(row),
            }
            for row in records
        ]
        return {
            "focus": {"kind": "technology", "label": choice["label"], "topic": slug},
            "choices": choices,
            "total": records[0].total if records else 0,
            "edges": edges,
        }


def citation_edges(conn, doc, ref):
    c = db.paper_citations.c
    work = conn.execute(
        sa.select(db.paper_citations).where(c.document_id == doc.id)
    ).first()
    if not work or not work.work_id:
        return []
    local = {
        r.work_id: r
        for r in conn.execute(
            sa.select(c.work_id, c.document_id, c.title).where(c.work_id.in_(work.refs))
        )
    }
    labels = dict(
        conn.execute(
            sa.select(db.work_titles).where(db.work_titles.c.work_id.in_(work.refs))
        ).all()
    )

    def edge(relation, citing, cited, target, label, checksum, checked, document_id):
        return dict(
            kind="arxiv" if document_id else "work",
            label=label,
            relation=relation,
            field="OpenAlex references",
            quote=f"{citing.split('/')[-1]} → {cited.split('/')[-1]}",
            record=ref,
            target=target,
            target_document=document_id,
            evidence_url=citing,
            evidence_checksum=checksum,
            evidence_date=checked,
        )

    result = []
    for other in conn.execute(
        sa.select(db.paper_citations)
        .where(sa.literal(work.work_id) == sa.any_(c.refs))
        .order_by(c.document_id)
    ):
        result.append(
            edge(
                "CITED_BY",
                other.work_id,
                work.work_id,
                other.work_id,
                other.title or other.work_id,
                other.checksum,
                other.checked_at,
                other.document_id,
            )
        )
    for url in sorted(work.refs, key=lambda r: (r not in local, r not in labels, r)):
        peer = local.get(url)
        result.append(
            edge(
                "CITES",
                work.work_id,
                url,
                url,
                (peer.title if peer else None) or labels.get(url) or url.split("/")[-1],
                work.checksum,
                work.checked_at,
                peer.document_id if peer else None,
            )
        )
    return result


@router.get("/bibliography")
def bibliography():
    c = db.paper_citations.c
    with db.engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                sa.select(
                    c.document_id,
                    d.title,
                    sa.func.cardinality(c.refs).label("references"),
                )
                .join_from(db.paper_citations, db.documents)
                .where(sa.func.cardinality(c.refs) > 0)
                .order_by(c.checked_at.desc(), c.document_id)
                .limit(4)
            ).mappings()
        ]


@router.get("/models")
def models():
    m = db.model_snapshots.c
    with db.engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                sa.select(db.model_snapshots).order_by(
                    m.model_id, m.updated_at.desc(), m.observed_at.desc()
                )
            ).mappings()
        ]


@router.get("/publishers")
def publishers():
    with db.engine().connect() as conn:
        return list(
            conn.scalars(
                sa.select(d.authors[sa.literal_column("1")])
                .where(d.source == "rss")
                .distinct()
                .order_by(d.authors[sa.literal_column("1")])
            )
        )


@router.get("/repositories/{document_id}/maintenance")
def maintenance(document_id: int):
    with db.engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                sa.select(db.repo_signals)
                .where(db.repo_signals.c.document_id == document_id)
                .order_by(db.repo_signals.c.kind)
            ).mappings()
        ]


@router.get("/coverage")
def coverage():
    from satori.analytics import observed_coverage

    return observed_coverage(db.engine(), datetime.now(UTC).date())
