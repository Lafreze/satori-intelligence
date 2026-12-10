"""Resolve observed follow-ups against the papers already included in a watch."""

import sqlalchemy as sa


def developments(conn, watch, settings, now):
    if "arxiv" not in settings.sources:
        return [], 0
    # A release needs two receipts: the paper's code assertion and the release itself.
    query = sa.text("""
      WITH tracked AS (
        SELECT n.url AS paper, n.label AS paper_title,n.document_id
        FROM watch_seen s JOIN artifact_nodes n ON n.document_id=s.document_id
        WHERE s.watch_id=:watch AND n.kind='paper'
      ), candidates AS (
        SELECT t.*, l.id proof, NULL::integer bridge, l.object target, 'Code availability' kind,
               l.object identity,l.source_date,l.observed_at
        FROM tracked t JOIN artifact_links l ON l.subject=t.paper AND l.relation='Code available at'
        UNION ALL
        SELECT t.*, r.id,l.id,r.object,'Code release',r.origin,r.source_date,r.observed_at
        FROM tracked t JOIN artifact_links l ON l.subject=t.paper AND l.relation='Code available at'
        JOIN artifact_links r ON r.subject=l.object AND r.relation='Published release'
        UNION ALL
        SELECT t.*, r.id,NULL,r.subject,'Reported reproduction',concat_ws(chr(31),r.origin,r.quote),r.source_date,r.observed_at
        FROM tracked t JOIN artifact_links r ON r.object=t.paper AND r.relation='Reports reproduction of'
      ), keyed AS (
        SELECT *,encode(sha256(convert_to(concat_ws(chr(31),paper,kind,identity),'UTF8')),'hex') event_key
        FROM candidates WHERE source_date <= :until AND (source_date >= :since OR
            (kind <> 'Code release' AND observed_at BETWEEN :since AND :until))
      ), dedup AS (
        SELECT DISTINCT ON(event_key) k.* FROM keyed k
        WHERE NOT EXISTS(SELECT 1 FROM watch_link_seen v WHERE v.watch_id=:watch AND v.event_key=k.event_key)
        ORDER BY event_key,proof,bridge
      )
      SELECT dedup.*,n.label AS target_title,row_to_json(first_proof) AS first_proof,row_to_json(second_proof) AS second_proof,count(*) OVER() AS total
      FROM dedup JOIN artifact_nodes n ON n.url=dedup.target
      JOIN artifact_links first_proof ON first_proof.id=dedup.proof
      LEFT JOIN artifact_links second_proof ON second_proof.id=dedup.bridge
      ORDER BY dedup.source_date DESC,event_key LIMIT :cap
    """)
    rows = conn.execute(
        query,
        dict(watch=watch.id, since=watch.tracking_since, until=now, cap=settings.limit),
    ).all()
    return [
        dict(
            key=r.event_key,
            kind=r.kind,
            paper=r.paper,
            paper_title=r.paper_title,
            document_id=r.document_id,
            target=r.target,
            target_title=r.target_title,
            date=r.source_date.isoformat(),
            evidence=[receipt(v) for v in (r.second_proof, r.first_proof) if v],
        )
        for r in rows
    ], rows[0].total if rows else 0


def receipt(row):
    dates = {
        k: (v.isoformat() if hasattr(v, "isoformat") else v)
        for k, v in row.items()
        if k in ("source_date", "observed_at")
    }
    return (
        {
            key: row[key]
            for key in (
                "subject",
                "relation",
                "object",
                "locator",
                "quote",
                "revision",
                "checksum",
            )
        }
        | dates
        | {
            "source": row["evidence_url"],
            "date_basis": "observation"
            if row["origin"].startswith(("readme:", "paper-page:"))
            else "source",
        }
    )
