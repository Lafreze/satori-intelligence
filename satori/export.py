"""Publish a consistent, local research snapshot for offline SQL analysis."""

import argparse
import hashlib
import json
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import sqlalchemy as sa

from satori import db


def default_json(value: object) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Unsupported value {type(value).__name__}")


def parquet(
    conn: sa.Connection,
    analytics: duckdb.DuckDBPyConnection,
    table: sa.Table,
    destination: Path,
    columns: dict[str, str],
) -> int:
    """Provide a fixed schema even when the source table is empty."""
    staging = destination.with_suffix(".jsonl")
    count = 0
    with staging.open("w", encoding="utf-8") as output:
        query = sa.select(*(table.c[key] for key in columns)).order_by(
            *table.primary_key.columns
        )
        for row in conn.execution_options(yield_per=512).execute(query).mappings():
            output.write(
                json.dumps(dict(row), default=default_json, ensure_ascii=False) + "\n"
            )
            count += 1
    # All SQL identifiers and types come from the static dataset definitions below.
    schema = ", ".join(f"'{key}': '{value}'" for key, value in columns.items())
    analytics.execute(
        f"COPY (SELECT * FROM read_json($1, format='newline_delimited', columns={{{schema}}})) TO $2 (FORMAT PARQUET)",
        [str(staging), str(destination)],
    )
    staging.unlink()
    return count


def export(engine: sa.Engine, destination: Path) -> dict:
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(f"Choose a new snapshot directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(dir=destination.parent, prefix=".satori-"))
    try:
        for layer in ("bronze", "silver", "gold"):
            (stage / layer).mkdir()
        with (
            engine.connect().execution_options(
                isolation_level="REPEATABLE READ"
            ) as conn,
            duckdb.connect() as analytics,
        ):
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))
            counts = {}
            for digest, body in conn.execution_options(yield_per=1).execute(
                sa.select(db.raw_objects)
            ):
                if hashlib.sha256(body).hexdigest() != digest:
                    raise ValueError("Raw payload checksum mismatch")
                (stage / "bronze" / digest).write_bytes(body)
            for name, (table, fields) in DATASETS.items():
                counts[name] = parquet(
                    conn,
                    analytics,
                    table,
                    stage / "silver" / (name + ".parquet"),
                    fields,
                )
            analytics.execute(
                """COPY (SELECT CAST(published_at AT TIME ZONE 'UTC' AS DATE) AS day,
                source, primary_topic, count(*) AS documents FROM read_parquet($1) GROUP BY ALL
                ORDER BY day, source, primary_topic) TO $2 (FORMAT PARQUET)""",
                [
                    str(stage / "silver/documents.parquet"),
                    str(stage / "gold/publication_counts.parquet"),
                ],
            )
            analytics.execute(
                """COPY (SELECT source, status, count(*) AS runs, sum(applied) AS applied,
                sum(unchanged) AS unchanged FROM read_parquet($1) WHERE replay_of IS NULL
                GROUP BY ALL ORDER BY source, status) TO $2 (FORMAT PARQUET)""",
                [
                    str(stage / "silver/ingestion_runs.parquet"),
                    str(stage / "gold/intake_quality.parquet"),
                ],
            )
        manifest = {
            "schema_version": 1,
            "exported_at": datetime.now(UTC).isoformat(),
            "rows": counts,
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        stage.rename(destination)
        return manifest
    finally:
        if stage.exists():
            shutil.rmtree(stage)


DATASETS = {
    "documents": (
        db.documents,
        {
            "id": "BIGINT",
            "source": "VARCHAR",
            "external_id": "VARCHAR",
            "type": "VARCHAR",
            "version": "INTEGER",
            "title": "VARCHAR",
            "abstract": "VARCHAR",
            "authors": "VARCHAR[]",
            "topics": "VARCHAR[]",
            "primary_topic": "VARCHAR",
            "attributes": "JSON",
            "canonical_url": "VARCHAR",
            "published_at": "TIMESTAMPTZ",
            "updated_at": "TIMESTAMPTZ",
            "ingested_at": "TIMESTAMPTZ",
            "run_id": "BIGINT",
            "schema_version": "INTEGER",
        },
    ),
    "ingestion_runs": (
        db.runs,
        {
            "id": "BIGINT",
            "source": "VARCHAR",
            "request_url": "VARCHAR",
            "started_at": "TIMESTAMPTZ",
            "finished_at": "TIMESTAMPTZ",
            "status": "VARCHAR",
            "raw_sha256": "VARCHAR",
            "replay_of": "BIGINT",
            "applied": "INTEGER",
            "unchanged": "INTEGER",
            "errors": "JSON",
        },
    ),
    "repo_snapshots": (
        db.snapshots,
        {
            "document_id": "BIGINT",
            "run_id": "BIGINT",
            "stars": "INTEGER",
            "forks": "INTEGER",
            "open_issues": "INTEGER",
        },
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(json.dumps(export(db.engine(), parser.parse_args().destination)))


if __name__ == "__main__":
    main()
