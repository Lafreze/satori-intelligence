"""Measure sequential HTTP latency of the keyword search endpoint."""

import argparse
import json
import math
import statistics
import time

import httpx

TERMS = (
    "agent",
    "retrieval",
    "transformer",
    "evaluation",
    "multimodal",
    "memory",
    "reasoning",
    "language model",
    "inference",
    "no-match-test-8675309",
)


def measure(origin: str, rounds: int) -> dict:
    timings = []
    with httpx.Client(base_url=origin, timeout=15) as client:
        count = client.get("/api/v1/overview").raise_for_status().json()["total"]
        for cycle in range(rounds + 1):
            for term in TERMS:
                start = time.perf_counter()
                response = client.get(
                    "/api/v1/search", params={"q": term, "page_size": 10}
                )
                response.raise_for_status()
                elapsed = (time.perf_counter() - start) * 1000
                if cycle:
                    timings.append(elapsed)
    return {
        "indexed_at_start": count,
        "requests": len(timings),
        "concurrency": 1,
        "p50_ms": round(statistics.median(timings), 1),
        "p95_ms": round(sorted(timings)[math.ceil(0.95 * len(timings)) - 1], 1),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("Use at least one measured round")
    print(json.dumps(measure(args.origin, args.rounds)))
