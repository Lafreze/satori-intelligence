"""Refresh public bibliographic metadata and versioned model cards off the request path."""

import hashlib
import json
import logging
import os
import re
from datetime import UTC, datetime, timedelta

import httpx
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from satori import db, repo_signals

OPENALEX = "https://api.openalex.org/works"
WORK = re.compile(r"https://openalex\.org/(W[0-9]+)")
MODELS = (
    "Qwen/Qwen2.5-1.5B-Instruct",
    "google/gemma-3-4b-it",
    "BAAI/bge-m3",
    "openai/whisper-large-v3",
)


def archive(conn, body):
    digest = hashlib.sha256(body).hexdigest()
    conn.execute(
        insert(db.raw_objects).values(sha256=digest, body=body).on_conflict_do_nothing()
    )
    return digest


def read_works(client, field, values, fields):
    if not values:
        return []
    response = client.get(
        OPENALEX,
        params={
            "filter": field + ":" + "|".join(values),
            "select": fields,
            "per_page": len(values),
            **(
                {"api_key": os.environ["OPENALEX_API_KEY"]}
                if os.getenv("OPENALEX_API_KEY")
                else {}
            ),
        },
    )
    # Avoid putting URLs containing credentials in an exception or log.
    if response.status_code != 200:
        raise ValueError(f"OpenAlex returned HTTP {response.status_code}")
    data = response.json()
    if not isinstance(data.get("results"), list):
        raise ValueError("Invalid OpenAlex response")
    return data["results"]


def refresh_references(engine, client):
    now = datetime.now(UTC)
    c, d = db.paper_citations.c, db.documents.c
    with engine.connect() as conn:
        papers = conn.execute(
            sa.select(d.id, d.external_id)
            .select_from(db.documents.outerjoin(db.paper_citations))
            .where(
                d.source == "arxiv",
                sa.or_(c.checked_at.is_(None), c.checked_at < now - timedelta(days=30)),
            )
            .order_by(c.checked_at.asc().nulls_first(), d.published_at, d.id)
            .limit(40)
        ).all()
    identities = {"10.48550/arxiv." + p.external_id.lower(): p.id for p in papers}
    results = read_works(
        client, "doi", list(identities), "id,doi,title,referenced_works"
    )
    found = {}
    for work in results:
        doi = (work.get("doi") or "").lower().removeprefix("https://doi.org/")
        if doi in identities and WORK.fullmatch(work["id"]):
            found[identities[doi]] = work
    with engine.begin() as conn:
        all_refs = []
        for paper in papers:
            work = found.get(paper.id)
            refs = list(
                dict.fromkeys(
                    r
                    for r in (work or {}).get("referenced_works", [])
                    if WORK.fullmatch(r)
                )
            )
            all_refs.extend(refs)
            values = dict(
                document_id=paper.id,
                checked_at=now,
                work_id=work["id"] if work else None,
                title=work.get("title") if work else None,
                refs=refs,
                checksum=archive(
                    conn, json.dumps(work, ensure_ascii=False, sort_keys=True).encode()
                )
                if work
                else None,
            )
            stmt = insert(db.paper_citations).values(**values)
            conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=[c.document_id],
                    set_=values,
                    where=c.checked_at < now,
                )
            )
        needed = list(dict.fromkeys(all_refs))
        if needed:
            known = set(
                conn.scalars(
                    sa.select(db.work_titles.c.work_id).where(
                        db.work_titles.c.work_id.in_(needed)
                    )
                )
            )
            needed = [r.split("/")[-1] for r in needed if r not in known][:100]
    names = [
        {"work_id": item["id"], "title": item["title"]}
        for item in read_works(client, "openalex", needed, "id,title")
        if WORK.fullmatch(item["id"]) and item.get("title")
    ]
    if names:
        with engine.begin() as conn:
            conn.execute(insert(db.work_titles).on_conflict_do_nothing(), names)
    return len(papers)


def refresh_model(engine, client, name):
    response = client.get("https://huggingface.co/api/models/" + name)
    response.raise_for_status()
    model = response.json()
    if (
        model["id"] != name
        or model.get("private")
        or not re.fullmatch(r"[a-f0-9]{40}", model["sha"])
    ):
        raise ValueError("Unrecognized model revision")
    card = model.get("cardData") or {}
    license = card.get("license")
    if isinstance(license, list):
        license = ", ".join(license)
    with engine.begin() as conn:
        if conn.scalar(
            sa.select(db.model_snapshots.c.revision).where(
                db.model_snapshots.c.model_id == name,
                db.model_snapshots.c.revision == model["sha"],
            )
        ):
            return
        conn.execute(
            insert(db.model_snapshots)
            .values(
                model_id=name,
                revision=model["sha"],
                observed_at=datetime.now(UTC),
                updated_at=datetime.fromisoformat(model["lastModified"]),
                task=model.get("pipeline_tag"),
                library=model.get("library_name"),
                license=license,
                checksum=archive(conn, response.content),
            )
            .on_conflict_do_nothing()
        )


def refresh(engine):
    with httpx.Client(
        timeout=25, headers={"User-Agent": "SatoriIntelligence/0.2"}
    ) as client:
        repo_signals.observe(engine, client, archive)
        for name in MODELS:
            try:
                refresh_model(engine, client, name)
            except (ValueError, KeyError, httpx.HTTPError) as exc:
                logging.warning(
                    "Model %s refresh deferred (%s)", name, type(exc).__name__
                )
        try:
            for _ in range(4):
                if refresh_references(engine, client) < 40:
                    break
        except (ValueError, KeyError, httpx.HTTPError) as exc:
            logging.warning(
                "OpenAlex refresh deferred (%s)",
                str(exc) if isinstance(exc, ValueError) else type(exc).__name__,
            )


if __name__ == "__main__":
    refresh(db.engine())
