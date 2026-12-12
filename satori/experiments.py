"""Read experimental measurements from version-pinned arXiv HTML tables."""

import json
import logging
import re
import subprocess
import sys
import zlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from threading import BoundedSemaphore, Lock
from time import monotonic

import httpx
import sqlalchemy as sa
from fastapi import APIRouter
from sqlalchemy.dialects.postgresql import insert

from satori import db
from satori.experiment_parser import parse as parse

router = APIRouter(prefix="/api/v1/experiments")
VERSION = re.compile(
    r"(?:[0-9]{4}\.[0-9]{4,5}|[a-z][a-zA-Z.\-]+/[0-9]{7})v[1-9][0-9]{0,3}"
)
SAMPLES = Path(__file__).with_name("experiment_samples.json")
slots = BoundedSemaphore(2)
requests = deque()
request_lock = Lock()


class SourceError(ValueError):
    pass


@cache
def bundled_samples():
    return json.loads(SAMPLES.read_text())


# Bump the key when the table format or extraction semantics change.
PARSER_VERSION = 1
MAX_CACHED_PAPERS = 512


def parse_isolated(body, version):
    # BeautifulSoup's tree and Python allocator arenas die with the child.
    try:
        result = subprocess.run(
            [sys.executable, "-m", "satori.experiment_parser", version],
            input=body,
            stdout=subprocess.PIPE,
            check=True,
            timeout=8,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise SourceError("unavailable") from exc


def fetch_paper(version):
    with request_lock:
        now = monotonic()
        while requests and requests[0] < now - 60:
            requests.popleft()
        if len(requests) >= 12:
            raise SourceError("busy")
        requests.append(now)
    with httpx.stream(
        "GET",
        "https://arxiv.org/html/" + version,
        timeout=10,
        headers={"User-Agent": "SatoriIntelligence/1.0"},
    ) as r:
        if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
            raise SourceError("unavailable")
        body = bytearray()
        for chunk in r.iter_bytes():
            if monotonic() - now > 12:
                raise SourceError("unavailable")
            body.extend(chunk)
            if len(body) > 4_000_000:
                raise SourceError("too_large")
    return parse_isolated(body, version)


def cached_paper(conn, version):
    t = db.experiment_cache
    packed = conn.scalar(
        sa.select(t.c.payload).where(
            t.c.version == version,
            t.c.parser_version == PARSER_VERSION,
            t.c.created_at > sa.func.now() - sa.text("interval '30 days'"),
        )
    )
    if packed is not None:
        return json.loads(zlib.decompress(packed))
    return None


def save_paper(conn, version, parsed):
    payload = zlib.compress(
        json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).encode(), level=3
    )
    if len(payload) > 512 * 1024:
        return
    t = db.experiment_cache
    # Serialize eviction only after parsing, so unrelated reads and downloads can run concurrently.
    conn.execute(sa.text("SELECT pg_advisory_xact_lock(730127)"))
    stmt = insert(t).values(
        version=version, parser_version=PARSER_VERSION, payload=payload
    )
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=[t.c.version],
            set_={
                "parser_version": PARSER_VERSION,
                "created_at": sa.func.now(),
                "payload": payload,
            },
        )
    )
    oldest = (
        sa.select(t.c.version)
        .order_by(t.c.created_at.desc(), t.c.version)
        .offset(MAX_CACHED_PAPERS)
    )
    conn.execute(t.delete().where(t.c.version.in_(oldest)))


def load(version, full=False):
    if not VERSION.fullmatch(version):
        raise SourceError("invalid")
    samples = bundled_samples()
    if version in samples and not full:
        return samples[version]
    engine = db.engine()
    try:
        with engine.connect() as conn:
            hit = cached_paper(conn, version)
        if hit is not None:
            return hit
    except sa.exc.SQLAlchemyError:
        logging.warning("Experiment cache unavailable")
    if not slots.acquire(blocking=False):
        raise SourceError("busy")
    try:
        # Coordinate the API and Research worker on simultaneous requests for one revision.
        parsed = None
        try:
            with engine.begin() as conn:
                conn.execute(
                    sa.text("SELECT pg_advisory_xact_lock(730128,hashtext(:revision))"),
                    {"revision": version},
                )
                hit = cached_paper(conn, version)
                if hit is not None:
                    return hit
                parsed = fetch_paper(version)
                save_paper(conn, version, parsed)
                return parsed
        except sa.exc.SQLAlchemyError:
            logging.warning("Experiment cache write unavailable")
            return parsed if parsed is not None else fetch_paper(version)
    finally:
        slots.release()


def paper(version: str, full=False):
    try:
        return load(version, full)
    except SourceError as exc:
        return {"version": version, "error": str(exc)}
    except httpx.HTTPError:
        return {"version": version, "error": "unavailable"}


def normalized(text):
    return " ".join(text.casefold().split())


def choose(paper, anchor, method, reference):
    tables = paper.get("tables", [])
    if not tables:
        return dict(
            paper=paper,
            options=[],
            methods=[],
            selected="",
            method="",
            reference="",
            records=[],
        )
    table = next((t for t in tables if t["anchor"] == anchor), tables[0])
    ms = table["measurements"]
    methods = list(dict.fromkeys(m["method"] for m in ms))
    if method not in methods:
        method = next(
            (m["method"] for m in ms if m.get("paired_reference")), methods[-1]
        )
    if reference is None:
        reported = {
            m["paired_reference"]
            for m in ms
            if m["method"] == method and m.get("paired_reference")
        }
        reference = next(iter(reported)) if len(reported) == 1 else ""
    reference = reference if reference in methods and reference != method else ""

    def comparison_key(m):
        return (
            m["dataset"],
            m["metric"],
            m["unit"],
            tuple(sorted(m["conditions"].items())),
        )

    references = {}
    if reference:
        for candidate in ms:
            if candidate["method"] == reference:
                references.setdefault(comparison_key(candidate), []).append(candidate)
    records = []
    for m in ms:
        if m["method"] != method:
            continue
        candidates = (
            references.get(comparison_key(m), [])
            if m.get("paired_reference") in (None, "", reference)
            else []
        )
        same_row = [b for b in candidates if b["row"] == m["row"]]
        pool = same_row or candidates
        records.append(dict(m, baseline=pool[0] if len(pool) == 1 else None))
    return dict(
        paper={k: v for k, v in paper.items() if k != "tables"},
        options=[dict(anchor=t["anchor"], caption=t["caption"]) for t in tables],
        methods=methods,
        selected=table["anchor"],
        method=method,
        reference=reference,
        records=records,
    )


def assessment(left, right):
    issues = []
    keys = dict.fromkeys(
        [
            "metric",
            "unit",
            "split",
            "protocol",
            "version",
            *left["conditions"],
            *right["conditions"],
        ]
    )
    for key in keys:
        a, b = [
            m.get(key) if key in ("metric", "unit") else m["conditions"].get(key)
            for m in (left, right)
        ]
        if not a and not b and key in ("shots", "configuration"):
            continue
        if not a or not b:
            issues.append(["missing", key])
        elif normalized(a) != normalized(b):
            issues.append(["different", key])
    return issues


def compare_records(left, right):
    groups = {}
    for side, records in enumerate((left, right)):
        for m in records:
            groups.setdefault(normalized(m["dataset"]), ([], []))[side].append(m)
    rows = []
    pairs = []
    for a, b in groups.values():
        if len(a) <= 1 and len(b) <= 1:
            pairs.append((a, b))
            continue
        # Pair only unique matches on dataset, metric and every recorded condition.
        remaining_a, remaining_b = list(a), list(b)

        def signature(m):
            return (
                normalized(m["metric"]),
                normalized(m["unit"]),
                tuple(sorted((k, normalized(v)) for k, v in m["conditions"].items())),
            )

        for m in a:
            sig = signature(m)
            matches = [n for n in remaining_b if signature(n) == sig]
            if len(matches) == 1 and sum(signature(n) == sig for n in a) == 1:
                pairs.append(([m], matches))
                remaining_a.remove(m)
                remaining_b.remove(matches[0])
        if remaining_a or remaining_b:
            pairs.append((remaining_a, remaining_b))
    for a, b in pairs:
        if not a or not b:
            issues = [["unpaired", "dataset"]]
        elif len(a) != 1 or len(b) != 1:
            issues = [["ambiguous", "conditions"]]
        else:
            issues = assessment(a[0], b[0])
        rows.append(
            dict(dataset=(a or b)[0]["dataset"], left=a, right=b, issues=issues)
        )
    return rows


@router.get("/compare")
def compare(
    left: str,
    right: str,
    lt: str = "",
    rt: str = "",
    lm: str = "",
    rm: str = "",
    lb: str | None = None,
    rb: str | None = None,
    full: bool = False,
):
    if not VERSION.fullmatch(left) or not VERSION.fullmatch(right):
        return {"error": "invalid"}
    if re.sub(r"v[0-9]+$", "", left) == re.sub(r"v[0-9]+$", "", right):
        return {"error": "same"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(paper, [left, right], [full, full])
    a = choose(a, lt, lm, lb)
    b = choose(b, rt, rm, rb)
    rows = compare_records(a.pop("records"), b.pop("records"))
    return dict(left=a, right=b, rows=rows)
