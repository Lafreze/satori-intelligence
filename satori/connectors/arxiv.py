"""The connector handles descriptive metadata only."""

import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode
from xml.etree.ElementTree import Element

import httpx
from defusedxml.ElementTree import fromstring

from satori.schemas import Paper

ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"
IDENTIFIER = re.compile(
    r"https?://arxiv\.org/abs/(?P<id>\d{4}\.\d{4,5}|[a-z][A-Za-z.\-]+/\d{7})v(?P<version>[1-9]\d*)"
)


def query_url(query: str, limit: int) -> str:
    if not 1 <= limit <= 100:
        raise ValueError("Expected between 1 and 100 records")
    return "https://export.arxiv.org/api/query?" + urlencode(
        {
            "search_query": query,
            "start": 0,
            "max_results": limit,
            "sortBy": "lastUpdatedDate",
            "sortOrder": "descending",
        }
    )


def fetch(
    url: str,
    get: Callable[..., httpx.Response] = httpx.get,
    sleep: Callable[[float], None] = time.sleep,
) -> bytes:
    for attempt in range(3):
        sleep(3 * 2**attempt)
        try:
            response = get(
                url,
                timeout=45,
                headers={
                    "User-Agent": "SatoriIntelligence/0.1 (+https://github.com/Lafreze/satori-intelligence)"
                },
            )
        except httpx.TransportError:
            if attempt == 2:
                raise
            continue
        if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
            retry = response.headers.get("Retry-After")
            if retry:
                delay = (
                    float(retry)
                    if retry.isdigit()
                    else (
                        parsedate_to_datetime(retry) - datetime.now(UTC)
                    ).total_seconds()
                )
                sleep(max(0, delay))
            continue
        response.raise_for_status()
        return response.content
    raise RuntimeError("Request attempts exhausted")


def entries(payload: bytes, expected_start: int | None = None) -> list[Element]:
    root = fromstring(payload, forbid_dtd=True)
    if root.tag != ATOM + "feed":
        raise ValueError("Expected an Atom feed")
    records = root.findall(ATOM + "entry")
    if expected_start is not None:
        ns = "{http://a9.com/-/spec/opensearch/1.1/}"
        start = int(root.findtext(ns + "startIndex", "-1"))
        total = int(root.findtext(ns + "totalResults", "-1"))
        if start != expected_start or total < 0 or (not records and start < total):
            raise ValueError(
                f"Invalid arXiv paging metadata for offset {expected_start}"
            )
    return records


def normalize(entry: Element) -> Paper:
    def field(key: str) -> str:
        return " ".join((entry.findtext(ATOM + key) or "").split())

    match = IDENTIFIER.fullmatch(field("id"))
    if not match:
        raise ValueError("Invalid arXiv entry identifier or API error entry")
    topics = list(
        dict.fromkeys(tag.get("term", "") for tag in entry.findall(ATOM + "category"))
    )
    primary = entry.find(ARXIV + "primary_category")
    external_id = match["id"]
    return Paper.model_validate(
        {
            "external_id": external_id,
            "version": int(match["version"]),
            "canonical_url": f"https://arxiv.org/abs/{external_id}v{match['version']}",
            "published_at": field("published"),
            "updated_at": field("updated"),
            "title": field("title"),
            "abstract": field("summary"),
            "authors": [
                a.findtext(ATOM + "name") or "" for a in entry.findall(ATOM + "author")
            ],
            "primary_topic": primary.get("term")
            if primary is not None
            else next(iter(topics), ""),
            "topics": topics,
        }
    )
