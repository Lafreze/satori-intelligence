"""Small known-item comparison on the December workspace corpus."""

import argparse
import json
import statistics
import time

import httpx

# One known relevant arXiv item per English query. Other relevant records are unjudged.
CASES = [
    (
        "How do conversational agents organize lasting memories around entities?",
        "2609.27279",
    ),
    (
        "open source voice agent supporting simultaneous two-way conversation",
        "2612.13684",
    ),
    (
        "reuse discarded drafts after tokens are rejected during speculative inference",
        "2609.14717",
    ),
    ("noisy handwritten exam sheets for evaluating document parsers", "2610.12363"),
    (
        "synthetic tables that preserve causal relationships using fuzzy distributions",
        "2609.34349",
    ),
    (
        "predict critical changes in nautical navigation charts with graph networks",
        "2609.02996",
    ),
]


def measure(origin: str):
    with httpx.Client(base_url=origin, timeout=30) as client:
        result = {}
        for mode in ("lexical", "semantic", "hybrid"):
            ranks = []
            times = []
            for query, target in CASES:
                start = time.perf_counter()
                response = client.get(
                    "/api/v1/search/ranked",
                    params={"q": query, "source": "arxiv", "mode": mode, "limit": 10},
                )
                response.raise_for_status()
                times.append(1000 * (time.perf_counter() - start))
                ids = [
                    hit["document"]["external_id"] for hit in response.json()["hits"]
                ]
                ranks.append(ids.index(target) + 1 if target in ids else None)
            result[mode] = {
                "ranks": ranks,
                "hit_at_10": sum(r is not None for r in ranks) / len(ranks),
                "mrr_at_10": round(sum(1 / r for r in ranks if r) / len(ranks), 3),
                "median_ms": round(statistics.median(times), 1),
            }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    print(json.dumps(measure(parser.parse_args().origin), indent=2))
