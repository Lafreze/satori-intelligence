import os
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime

import httpx


@dataclass(frozen=True)
class Payload:
    body: bytes
    etag: str | None = None


def fetch(url: str, previous: Payload | None, *, github: bool) -> Payload:
    """Called only for URLs produced by a configured source connector."""
    headers = {"User-Agent": "SatoriIntelligence/0.1"}
    if github:
        headers["Accept"] = "application/vnd.github+json"
        if token := os.getenv("SATORI_GITHUB_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
    if previous and previous.etag:
        headers["If-None-Match"] = previous.etag
    for attempt in range(3):
        try:
            response = httpx.get(
                url, headers=headers, timeout=30, follow_redirects=False
            )
        except httpx.TransportError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
            continue
        if response.status_code == 304 and previous:
            return previous
        if response.is_success:
            return Payload(response.content, response.headers.get("etag"))
        delay = retry_delay(response, attempt)
        if delay is None:
            response.raise_for_status()
        time.sleep(delay)
    response.raise_for_status()
    raise RuntimeError("Source returned no payload")


def retry_delay(response: httpx.Response, attempt: int) -> float | None:
    headers = response.headers
    limited = response.status_code == 429 or (
        response.status_code == 403
        and (
            headers.get("x-ratelimit-remaining") == "0"
            or "retry-after" in headers
            or "secondary rate limit" in response.text.lower()
        )
    )
    if not limited and response.status_code not in {500, 502, 503, 504}:
        return None
    if value := headers.get("retry-after"):
        return max(
            1,
            int(value)
            if value.isdigit()
            else parsedate_to_datetime(value).timestamp() - time.time(),
        )
    if (
        limited
        and headers.get("x-ratelimit-remaining") == "0"
        and (value := headers.get("x-ratelimit-reset"))
    ):
        return max(1, int(value) - time.time() + 1)
    return (60 if limited else 1) * 2**attempt
