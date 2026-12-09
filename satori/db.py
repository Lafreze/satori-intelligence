"""PostgreSQL tables shared by the worker and the read API."""

import os
from functools import cache

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY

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
