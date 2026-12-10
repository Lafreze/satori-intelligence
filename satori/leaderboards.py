"""Pin and normalize official benchmark releases outside the web request path."""

import hashlib
import json
import logging
import math
import re
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

import httpx
import sqlalchemy as sa
from bs4 import BeautifulSoup
from fastapi import APIRouter
from sqlalchemy.dialects.postgresql import insert

from satori import db

router = APIRouter(prefix="/api/v1")
SOURCES = {
    "MMMU": (
        "MMMU-Benchmark/MMMU-Benchmark.github.io",
        "leaderboard_data.json",
        "https://mmmu-benchmark.github.io/",
    ),
    "MathVista": (
        "mathvista/mathvista.github.io",
        "index.html",
        "https://mathvista.github.io/",
    ),
    "EvalPlus": (
        "evalplus/evalplus.github.io",
        "results.json",
        "https://evalplus.github.io/leaderboard.html",
    ),
}
SEED = Path(__file__).with_name("leaderboard_snapshot.json")


def ranking(name, field, protocol, candidates):
    entries = []
    for model, value, url in candidates:
        if value is None or value in ("-", "—", ""):
            continue
        score = float(value)
        if not model or not math.isfinite(score) or not 0 <= score <= 100:
            raise ValueError("Invalid leaderboard score")
        link = url if url and urlparse(url).scheme == "https" else None
        entries.append(dict(model=model, score=score, link=link))
    if not entries:
        raise ValueError("Empty official leaderboard")
    entries.sort(key=lambda e: (-e["score"], e["model"]))
    cutoff = entries[min(4, len(entries) - 1)]["score"]
    return dict(
        name=name,
        field=field,
        protocol=protocol,
        count=len(entries),
        entries=[e for e in entries if e["score"] >= cutoff],
    )


def extract_boards(source, body):
    if source == "MathVista":
        table = BeautifulSoup(body, "html.parser").select_one("table#results")
        if not table or [
            c.get_text(strip=True) for c in table.select("tr")[0].select("th,td")
        ][:6] != ["#", "Model", "Method", "Source", "Date", "ALL"]:
            raise ValueError("Unknown MathVista table")
        scores = []
        for row in table.select("tr")[1:]:
            cells = row.select("td")
            label = [c.get_text(" ", strip=True) for c in cells]
            if label and label[0].isdigit():
                a = cells[3].find("a", href=True)
                scores.append(
                    (label[1].rstrip(" 🥇🥈🥉"), label[5], a["href"] if a else None)
                )
        return [
            ranking(
                "MathVista",
                "Visual mathematics",
                "Test · 5,141 examples · overall accuracy (%)",
                scores,
            )
        ]
    data = json.loads(body)
    if source == "MMMU":
        rows = [
            x
            for x in data["leaderboardData"]
            if x["info"]["type"] in {"open_source", "proprietary"}
        ]
        return [
            ranking(
                title,
                "Multimodal understanding",
                protocol,
                (
                    (
                        x["info"]["name"],
                        (x.get(split) or {}).get("overall"),
                        x["info"].get("link"),
                    )
                    for x in rows
                ),
            )
            for split, title, protocol in [
                ("validation", "MMMU", "Validation · overall accuracy (%)"),
                ("pro", "MMMU-Pro", "Pro · overall accuracy (%)"),
            ]
        ]
    return [
        ranking(
            bench.title().replace("Humaneval", "HumanEval").replace("Mbpp", "MBPP"),
            "Code generation",
            protocol,
            (
                (name, x["pass@1"].get(bench), x.get("link"))
                for name, x in data.items()
                if x.get("prompted") is prompted
            ),
        )
        for bench in ("humaneval+", "mbpp+")
        for prompted, protocol in [
            (True, "Chat setting · greedy decoding · pass@1 (%)"),
            (False, "Direct code completion · greedy decoding · pass@1 (%)"),
        ]
    ]


def fetch_source(client, source, previous=None):
    repo, path, url = SOURCES[source]
    response = client.get(
        f"https://api.github.com/repos/{repo}/commits",
        params={"path": path, "per_page": 1},
    )
    response.raise_for_status()
    commit = response.json()[0]
    sha = commit["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Invalid source revision")
    if previous and previous["revision"] == sha:
        return previous
    raw = f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"
    resp = client.get(raw)
    resp.raise_for_status()
    return dict(
        source=source,
        revision=sha,
        date=commit["commit"]["committer"]["date"],
        url=url,
        snapshot=f"https://github.com/{repo}/blob/{sha}/{path}",
        sha256=hashlib.sha256(resp.content).hexdigest(),
        boards=extract_boards(source, resp.content),
    )


@cache
def bundled():
    return json.loads(SEED.read_text())


def current(engine):
    with engine.connect() as conn:
        saved = dict(
            conn.execute(
                sa.select(db.sota_sources.c.name, db.sota_sources.c.payload)
            ).all()
        )
    return {**bundled(), **saved}


def refresh(engine, client):
    previous = current(engine)
    for source in SOURCES:
        started = datetime.now(UTC)
        try:
            data = fetch_source(client, source, previous.get(source))
            with engine.begin() as conn:
                stmt = insert(db.sota_sources).values(
                    name=source, payload=data, checked_at=started
                )
                conn.execute(
                    stmt.on_conflict_do_update(
                        index_elements=["name"],
                        set_={"payload": data, "checked_at": started},
                        where=db.sota_sources.c.checked_at < started,
                    )
                )
        except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError) as exc:
            logging.warning(
                "Leaderboard refresh deferred: %s (%s)", source, type(exc).__name__
            )


@router.get("/leaderboards")
def boards():
    return list(current(db.engine()).values())
