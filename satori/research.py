"""Durable research jobs. State transitions and events commit together."""

import argparse
import logging
import subprocess
import sys
import time
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

import httpx
import sqlalchemy as sa
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.dialects.postgresql import insert

from satori import collection, db
from satori.claim_checks import (
    ComparisonScope,
    audit_comparison,
    finding_verdict,
    table_passages,
)
from satori.embeddings import MODEL, index_batch
from satori.reports import (
    PROMPT_VERSION,
    Evidence,
    Finding,
    ModelOutputError,
    TablePassage,
    TokenBudgetExceeded,
    archived_matches,
    configured_model,
    extract,
    synthesize,
)
from satori.retrieval import Scope, rank
from satori.watchtower import run_due

TERMINAL = ("Completed", "NeedsReview", "BudgetExceeded", "Failed", "Cancelled")
RESEARCH_LOCK = 730126


class ResearchRequest(Scope):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
    ]
    comparison: ComparisonScope | None = None
    include_context: bool = False
    max_sources: int = Field(default=5, ge=1, le=8)
    synthesis: bool = False
    max_output_tokens: int = Field(default=700, ge=128, le=1600)
    request_key: UUID | None = None
    language: Literal["English", "Chinese", "Japanese"] = "English"


class Report(BaseModel):
    question: str
    encoder: str = MODEL
    method: str = "Local source excerpts"
    prompt_version: str | None = None
    model: str | None = None
    usage: dict[str, int] = Field(default_factory=dict)
    eligible: int
    indexed: int
    evidence: list[Evidence]
    table_evidence: list[TablePassage] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    comparison: dict | None = None
    finding_checks: list[dict] = Field(default_factory=list)
    limitations: list[str]


class Project(BaseModel):
    has_report: bool = False
    id: int
    question: str
    status: str
    settings: dict
    created_at: datetime
    updated_at: datetime


class Event(BaseModel):
    id: int
    status: str
    message: str
    created_at: datetime


class Interrupted(Exception):
    """A cancellation or another terminal transition won the race."""


def create(engine: sa.Engine, request: ResearchRequest) -> Project:
    settings = request.model_dump(mode="json", exclude={"question", "request_key"})
    if settings.get("comparison") is None:
        settings.pop("comparison", None)
    if not settings.get("include_context"):
        settings.pop("include_context", None)
    settings["model"] = configured_model() if request.synthesis else None
    if request.synthesis and not settings["model"]:
        raise ValueError(
            "Configure a synthesis endpoint and model before requesting analysis."
        )
    with engine.begin() as conn:
        stmt = (
            insert(db.projects)
            .values(
                question=request.question,
                request_key=request.request_key,
                settings=settings,
                status="Queued",
            )
            .on_conflict_do_nothing(index_elements=["request_key"])
        )
        row = conn.execute(stmt.returning(db.projects)).mappings().first()
        if row is None:
            existing = (
                conn.execute(
                    sa.select(db.projects).where(
                        db.projects.c.request_key == request.request_key
                    )
                )
                .mappings()
                .one()
            )
            if (
                existing["question"] != request.question
                or existing["settings"] != settings
            ):
                raise ValueError(
                    "Request identifier already used with different settings."
                )
            return Project(**existing, has_report=existing["report"] is not None)
        conn.execute(
            db.events.insert().values(
                project_id=row["id"],
                status="Queued",
                message="Research request received.",
            )
        )
        return Project(**row)


def transition(
    engine: sa.Engine,
    project_id: int,
    status: str,
    message: str,
    report: Report | None = None,
) -> None:
    values = {"status": status, "updated_at": sa.func.now()}
    if report is not None:
        values["report"] = report.model_dump(mode="json")
    with engine.begin() as conn:
        result = conn.execute(
            db.projects.update()
            .where(
                db.projects.c.id == project_id, db.projects.c.status.not_in(TERMINAL)
            )
            .values(**values)
        )
        if result.rowcount != 1:
            raise Interrupted()
        conn.execute(
            db.events.insert().values(
                project_id=project_id, status=status, message=message
            )
        )


def run_project(engine: sa.Engine, project: Project) -> None:
    request = ResearchRequest.model_validate(
        {"question": project.question, **project.settings}
    )

    def step(status: str, message: str, report: Report | None = None) -> None:
        transition(engine, project.id, status, message, report)

    if request.comparison and not request.include_context and not request.synthesis:
        step("Planning", "Prepare the selected paper revisions.")
        step("Retrieving", "Read versioned experimental tables.")
        step("Analyzing", "Pair dataset rows and identify baselines.")
        step(
            "Verifying", "Check reported values, baselines and experimental conditions."
        )
        audit = audit_comparison(request.comparison)
        report = Report(
            question=request.question,
            eligible=0,
            indexed=0,
            evidence=[],
            limitations=[],
            comparison=audit,
            method="Experimental evidence audit",
        )
        step(
            "Completed" if audit["rows"] else "NeedsReview",
            "Experimental evidence audit saved.",
            report,
        )
        return
    if request.synthesis and project.status in ("Analyzing", "Verifying"):
        step(
            "NeedsReview",
            "The prior synthesis attempt was interrupted. Its saved evidence is available for review.",
        )
        return
    step(
        "Planning",
        f"Search the indexed metadata for up to {request.max_sources} sources.",
    )
    step(
        "Retrieving",
        "Rank full-text and semantic candidates within the selected scope.",
    )
    result = rank(engine, request.question, request, request.max_sources)
    evidence = extract(request.question, result.hits) if result.hits else []
    report = Report(
        question=request.question,
        eligible=result.eligible,
        indexed=result.indexed,
        evidence=evidence,
        comparison=audit_comparison(request.comparison) if request.comparison else None,
        limitations=[
            "Coverage is limited to indexed metadata. Source-reported results have not been independently reproduced."
        ],
    )
    if evidence and not archived_matches(engine, evidence):
        report.evidence = []
        report.limitations.append(
            "At least one excerpt could not be reproduced from its archived response."
        )
        step(
            "NeedsReview",
            "Archive verification failed. The unverified excerpts were withheld.",
            report,
        )
        return
    if result.indexed < result.eligible:
        report.limitations.append(
            f"Semantic coverage at retrieval was {result.indexed} of {result.eligible} eligible records."
        )
    if request.synthesis and report.comparison:
        report.table_evidence = table_passages(
            report.comparison, request.question, len(evidence)
        )
    if not evidence and not report.table_evidence:
        step("NeedsReview", "No matching evidence in the selected scope.", report)
        return
    step("Analyzing", f"Captured {len(evidence)} revision-specific excerpts.", report)
    final_status = "Completed"
    message = "Evidence brief is ready."
    if request.synthesis:
        report.model = project.settings["model"]
        report.method = "Model-assisted synthesis"
        report.prompt_version = PROMPT_VERSION + (
            "-tables" if report.table_evidence else ""
        )
        report.limitations.append(
            "Model findings are interpretations. Check the cited passages for support."
        )
        try:
            if configured_model() != report.model:
                raise ValueError("Configured model changed after submission")
            summary, report.usage = synthesize(
                request.question,
                [*evidence, *report.table_evidence],
                request.language,
                request.max_output_tokens,
            )
            report.findings = summary.findings
            message = "Cited model findings and verified source excerpts are ready."
        except TokenBudgetExceeded as exc:
            report.usage = exc.usage
            final_status, message = (
                "BudgetExceeded",
                "Model output reached the token limit. Source excerpts are available.",
            )
        except ModelOutputError as exc:
            report.usage = exc.usage
            final_status, message = (
                "NeedsReview",
                "Model output failed format, language or citation checks. Source excerpts are available.",
            )
        except (ValueError, KeyError, IndexError, RuntimeError, httpx.HTTPError):
            final_status, message = (
                "NeedsReview",
                "Model synthesis was unavailable or failed citation validation. Source excerpts are available.",
            )
    step(
        "Verifying",
        "Check excerpt offsets and citation references against the retrieved revisions.",
    )
    for hit, passage in zip(result.hits, evidence, strict=True):
        original = getattr(hit.document, passage.field)
        if (
            not passage.quote
            or original[passage.start : passage.end] != passage.quote
            or passage.raw_sha256 != hit.checksum
        ):
            raise ValueError("Source revision verification failed")
    report.finding_checks = [
        finding_verdict(f, report.evidence, report.comparison, report.table_evidence)
        for f in report.findings
    ]
    step(final_status, message, report)


def work_one(engine: sa.Engine) -> bool:
    # One research job per workspace. PostgreSQL releases the session lock on worker exit.
    with engine.connect() as lock:
        if not lock.scalar(
            sa.text("SELECT pg_try_advisory_lock(:key)"), {"key": RESEARCH_LOCK}
        ):
            return False
        try:
            row = (
                lock.execute(
                    sa.select(db.projects)
                    .where(db.projects.c.status.not_in(TERMINAL))
                    .order_by(db.projects.c.id)
                    .limit(1)
                )
                .mappings()
                .first()
            )
            lock.commit()
            if row is None:
                return False
            project = Project(**row)
            try:
                run_project(engine, project)
            except Interrupted:
                pass
            except Exception as exc:
                logging.error(
                    "Research project %s failed (%s)", project.id, type(exc).__name__
                )
                try:
                    transition(
                        engine,
                        project.id,
                        "Failed",
                        "Worker could not finish this request.",
                    )
                except Interrupted:
                    pass
            return True
        finally:
            lock.rollback()
            lock.execute(
                sa.text("SELECT pg_advisory_unlock(:key)"), {"key": RESEARCH_LOCK}
            )
            lock.commit()


def pending_work(engine: sa.Engine) -> tuple[bool, bool, bool]:
    """Probe all queues in one query. Acquire job locks only when work is due."""
    projects = sa.exists().where(db.projects.c.status.not_in(TERMINAL))
    watches = sa.exists().where(
        db.watches.c.active, db.watches.c.next_run <= sa.func.now()
    )
    with engine.connect() as conn:
        return tuple(
            conn.execute(sa.select(projects, watches, collection.pending())).one()
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once",
        action="store_true",
        help="Refresh embeddings and execute one pending project",
    )
    args = parser.parse_args()
    engine = db.engine()
    if args.once:
        while index_batch(engine):
            pass
        work_one(engine)
        run_due(engine)
        return
    # A rolling deployment may start this service before the API finishes migrating.
    while True:
        with engine.connect() as conn:
            if conn.scalar(
                sa.text("SELECT to_regclass('collection_schedule') IS NOT NULL")
            ):
                break
        time.sleep(3)
    collector = None
    retry_collection = 0.0
    next_index_scan = 0.0
    watch_retry = 0.0
    while True:
        indexed = 0
        if time.monotonic() >= next_index_scan:
            indexed = index_batch(engine)
            if not indexed:
                next_index_scan = time.monotonic() + 60
        has_projects, has_watches, has_collection = pending_work(engine)
        if collector is not None and collector.poll() is not None:
            collector = None
        if (
            has_collection
            and collector is None
            and time.monotonic() >= retry_collection
        ):
            # Exit after each batch to release parser memory. Research stays available.
            retry_collection = time.monotonic() + 30
            collector = subprocess.Popen(
                [sys.executable, "-m", "satori.worker", "--due"]
            )
        worked = has_projects and work_one(engine)
        watched = False
        if has_watches and time.monotonic() >= watch_retry:
            try:
                watched = run_due(engine)
            except Exception:
                logging.exception("Watchtower update failed")
                watch_retry = time.monotonic() + 60
        if not indexed and not worked and not watched:
            time.sleep(2)


if __name__ == "__main__":
    main()
