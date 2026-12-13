"""PostgreSQL tables shared by the worker and the read API."""

import hashlib
import os
from functools import cache

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, insert

metadata = sa.MetaData()
timestamp = sa.DateTime(timezone=True)
raw_objects = sa.Table(
    "raw_objects",
    metadata,
    sa.Column("sha256", sa.String(64), primary_key=True),
    sa.Column("body", sa.LargeBinary, nullable=False),
)
runs = sa.Table(
    "ingestion_runs",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("source", sa.Text, nullable=False),
    sa.Column("request_url", sa.Text, nullable=False),
    sa.Column("started_at", timestamp, nullable=False, server_default=sa.func.now()),
    sa.Column("finished_at", timestamp),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column("replay_of", sa.ForeignKey("ingestion_runs.id")),
    sa.Column("etag", sa.Text),
    sa.Column("raw_sha256", sa.ForeignKey("raw_objects.sha256")),
    sa.Column("applied", sa.Integer, nullable=False, server_default="0"),
    sa.Column("unchanged", sa.Integer, nullable=False, server_default="0"),
    sa.Column("errors", sa.JSON, nullable=False),
)
documents = sa.Table(
    "documents",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("source", sa.Text, nullable=False),
    sa.Column("external_id", sa.Text, nullable=False),
    sa.Column("type", sa.Text, nullable=False),
    sa.Column("version", sa.Integer, nullable=False),
    sa.Column("title", sa.Text, nullable=False),
    sa.Column("attributes", JSONB, nullable=False, server_default="{}"),
    sa.Column(
        "search_vector",
        TSVECTOR,
        sa.Computed(
            "to_tsvector('english'::regconfig, (title || ' '::text) || abstract)",
            persisted=True,
        ),
    ),
    sa.Column("abstract", sa.Text, nullable=False),
    sa.Column("authors", ARRAY(sa.Text), nullable=False),
    sa.Column("topics", ARRAY(sa.Text), nullable=False),
    sa.Column("primary_topic", sa.Text, nullable=False),
    sa.Column("canonical_url", sa.Text, nullable=False),
    sa.Column("published_at", timestamp, nullable=False),
    sa.Column("updated_at", timestamp, nullable=False),
    sa.Column("ingested_at", timestamp, server_default=sa.func.now(), nullable=False),
    sa.Column("run_id", sa.ForeignKey("ingestion_runs.id"), nullable=False),
    sa.Column("schema_version", sa.Integer, nullable=False, server_default="1"),
    sa.UniqueConstraint("source", "external_id", name="uq_documents_source_id"),
    sa.Index("ix_documents_updated_id", "updated_at", "id"),
)


bookmarks = sa.Table(
    "bookmarks",
    metadata,
    sa.Column(
        "document_id",
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("saved_at", timestamp, nullable=False, server_default=sa.func.now()),
    sa.Column("note", sa.Text, nullable=False, server_default=""),
    sa.Column("tags", ARRAY(sa.Text), nullable=False, server_default="{}"),
)
snapshots = sa.Table(
    "repo_snapshots",
    metadata,
    sa.Column("document_id", sa.ForeignKey("documents.id"), primary_key=True),
    sa.Column("run_id", sa.ForeignKey("ingestion_runs.id"), primary_key=True),
    sa.Column("stars", sa.Integer, nullable=False),
    sa.Column("forks", sa.Integer, nullable=False),
    sa.Column("open_issues", sa.Integer, nullable=False),
)


embeddings = sa.Table(
    "document_embeddings",
    metadata,
    sa.Column(
        "document_id",
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("run_id", sa.ForeignKey("ingestion_runs.id"), nullable=False),
    sa.Column("model", sa.Text, nullable=False),
    sa.Column("embedding", Vector(256), nullable=False),
)

sa.Index("ix_documents_search_text", documents.c.search_vector, postgresql_using="gin")


projects = sa.Table(
    "research_projects",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("request_key", sa.Uuid, unique=True),
    sa.Column("question", sa.Text, nullable=False),
    sa.Column("settings", JSONB, nullable=False),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column("created_at", timestamp, server_default=sa.func.now(), nullable=False),
    sa.Column("updated_at", timestamp, server_default=sa.func.now(), nullable=False),
    sa.Column("report", JSONB),
)
events = sa.Table(
    "research_events",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column(
        "project_id",
        sa.ForeignKey("research_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column("message", sa.Text, nullable=False),
    sa.Column("created_at", timestamp, server_default=sa.func.now(), nullable=False),
)


watches = sa.Table(
    "watchlists",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("settings", JSONB, nullable=False),
    sa.Column("public", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.Column("tracking_since", timestamp, nullable=False),
    sa.Column("next_run", timestamp, nullable=False, index=True),
)
watch_reports = sa.Table(
    "watch_reports",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("watch_id", sa.ForeignKey("watchlists.id"), nullable=False, index=True),
    sa.Column("created_at", timestamp, nullable=False),
    sa.Column("summary", sa.Text, nullable=False),
    sa.Column("template", sa.Text, nullable=False),
    sa.Column("items", JSONB, nullable=False),
    sa.Column("alert", sa.Boolean, nullable=False),
    sa.Column("remaining", sa.Integer, nullable=False),
)
watch_seen = sa.Table(
    "watch_seen",
    metadata,
    sa.Column("watch_id", sa.ForeignKey("watchlists.id"), primary_key=True),
    sa.Column("document_id", sa.ForeignKey("documents.id"), primary_key=True),
    sa.Column("run_id", sa.ForeignKey("ingestion_runs.id"), nullable=False),
    sa.Column("snapshot", JSONB, nullable=False),
)


technologies = sa.Table(
    "technology_topics",
    metadata,
    sa.Column("slug", sa.Text, primary_key=True),
    sa.Column("label", sa.Text, nullable=False),
    sa.Column("pattern", sa.Text, nullable=False),
)
mentions = sa.Table(
    "document_topic_mentions",
    metadata,
    sa.Column(
        "document_id",
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("topic", sa.ForeignKey("technology_topics.slug"), primary_key=True),
    sa.Column("field", sa.Text, nullable=False),
    sa.Column("matched_text", sa.Text, nullable=False),
    sa.Index("ix_mentions_topic_document", "topic", "document_id"),
)


@cache
def engine() -> sa.Engine:
    if url := os.environ.get("DATABASE_URL"):
        return sa.create_engine(url, pool_pre_ping=True)
    url = sa.URL.create(
        "postgresql+psycopg",
        username=os.environ.get("POSTGRES_USER", "satori"),
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "db"),
        database=os.environ.get("POSTGRES_DB", "satori"),
    )
    return sa.create_engine(url, pool_pre_ping=True)


paper_citations = sa.Table(
    "paper_citations",
    metadata,
    sa.Column(
        "document_id",
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("work_id", sa.Text, index=True),
    sa.Column("title", sa.Text),
    sa.Column("refs", ARRAY(sa.Text), nullable=False),
    sa.Column("checksum", sa.ForeignKey("raw_objects.sha256")),
    sa.Column("checked_at", timestamp, nullable=False),
)

model_snapshots = sa.Table(
    "model_snapshots",
    metadata,
    sa.Column("model_id", sa.Text, primary_key=True),
    sa.Column("revision", sa.Text, primary_key=True),
    sa.Column("observed_at", timestamp, nullable=False),
    sa.Column("updated_at", timestamp, nullable=False),
    sa.Column("task", sa.Text),
    sa.Column("license", sa.Text),
    sa.Column("library", sa.Text),
    sa.Column("checksum", sa.ForeignKey("raw_objects.sha256"), nullable=False),
)

work_titles = sa.Table(
    "openalex_titles",
    metadata,
    sa.Column("work_id", sa.Text, primary_key=True),
    sa.Column("title", sa.Text, nullable=False),
)

repo_signals = sa.Table(
    "repo_signals",
    metadata,
    sa.Column(
        "document_id",
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("kind", sa.Text, primary_key=True),
    sa.Column("observed_at", timestamp, nullable=False),
    sa.Column("checksum", sa.ForeignKey("raw_objects.sha256"), nullable=False),
    sa.Column("info", JSONB, nullable=False),
)

finding_reviews = sa.Table(
    "finding_reviews",
    metadata,
    sa.Column(
        "project_id",
        sa.ForeignKey("research_projects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("finding", sa.Integer, primary_key=True),
    sa.Column("verdict", sa.Text, nullable=False),
    sa.Column("note", sa.Text, nullable=False),
    sa.Column("reviewed_at", timestamp, nullable=False),
)

artifact_nodes = sa.Table(
    "artifact_nodes",
    metadata,
    sa.Column("url", sa.Text, primary_key=True),
    sa.Column("kind", sa.Text, nullable=False, index=True),
    sa.Column("label", sa.Text, nullable=False),
    sa.Column("document_id", sa.ForeignKey("documents.id"), index=True),
    sa.Column("polled_at", timestamp),
)
artifact_inputs = sa.Table(
    "artifact_inputs",
    metadata,
    sa.Column("key", sa.Text, primary_key=True),
    sa.Column("stamp", sa.BigInteger, nullable=False),
    sa.Column("checksum", sa.ForeignKey("raw_objects.sha256"), nullable=False),
)
artifact_links = sa.Table(
    "artifact_links",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("origin", sa.ForeignKey("artifact_inputs.key"), nullable=False),
    sa.Column(
        "subject", sa.ForeignKey("artifact_nodes.url"), nullable=False, index=True
    ),
    sa.Column("relation", sa.Text, nullable=False),
    sa.Column(
        "object", sa.ForeignKey("artifact_nodes.url"), nullable=False, index=True
    ),
    sa.Column("evidence_url", sa.Text, nullable=False),
    sa.Column("locator", sa.Text, nullable=False),
    sa.Column("quote", sa.Text, nullable=False),
    sa.Column("revision", sa.Text, nullable=False),
    sa.Column("checksum", sa.ForeignKey("raw_objects.sha256"), nullable=False),
    sa.Column("source_date", timestamp, nullable=False),
    sa.Column("observed_at", timestamp, nullable=False),
    sa.UniqueConstraint(
        "origin", "subject", "relation", "object", name="uq_artifact_evidence"
    ),
)
watch_link_seen = sa.Table(
    "watch_link_seen",
    metadata,
    sa.Column(
        "watch_id", sa.ForeignKey("watchlists.id", ondelete="CASCADE"), primary_key=True
    ),
    sa.Column("event_key", sa.String(64), primary_key=True),
)
watch_reports.append_column(
    sa.Column("developments", JSONB, nullable=False, server_default="[]")
)


def archive(conn, body):
    digest = hashlib.sha256(body).hexdigest()
    conn.execute(
        insert(raw_objects).values(sha256=digest, body=body).on_conflict_do_nothing()
    )
    return digest


sota_sources = sa.Table(
    "sota_sources",
    metadata,
    sa.Column("name", sa.Text, primary_key=True),
    sa.Column("payload", JSONB, nullable=False),
    sa.Column("checked_at", timestamp, nullable=False),
)

experiment_cache = sa.Table(
    "experiment_cache",
    metadata,
    sa.Column("version", sa.Text, primary_key=True),
    sa.Column("parser_version", sa.Integer, nullable=False),
    sa.Column("payload", sa.LargeBinary, nullable=False),
    sa.Column("created_at", timestamp, nullable=False, server_default=sa.func.now()),
)


collection_schedule = sa.Table(
    "collection_schedule",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
    sa.CheckConstraint("id = 1"),
    sa.Column("settings", JSONB, nullable=False),
    sa.Column("next_run", timestamp),
    sa.Column("batch", sa.Integer, nullable=False),
    sa.Column("status", sa.Text, nullable=False),
    sa.Column("trigger", sa.Text),
    sa.Column("started_at", timestamp),
    sa.Column("finished_at", timestamp),
    sa.Column("result", JSONB),
)
