"""Measure the same known-item questions in three languages against the local index."""

import argparse
import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from research_retrieval import CASES

QUESTIONS = {
    "en": [query for query, _ in CASES],
    "zh": [
        "对话智能体如何围绕实体组织长期记忆？",
        "支持双向同时通话的开源语音智能体",
        "推测解码中词元被拒后如何重用丢弃的草稿？",
        "用于评估文档解析器的带噪手写试卷",
        "使用模糊分布保留因果关系的合成数据表",
        "如何用图神经网络预测航海图的关键变化？",
    ],
    "ja": [
        "対話エージェントは実体ごとの長期記憶をどう整理するか",
        "同時双方向会話を支えるオープンソースの音声エージェント",
        "投機的デコードでトークンが棄却された後に草稿を再利用する方法",
        "文書解析器の評価に使うノイズを含む手書き試験用紙",
        "ファジー分布で因果関係を保存する合成データの表",
        "海図の重要な変化をグラフニューラルネットで予測する方法",
    ],
}


def measure(origin):
    rows = []
    with httpx.Client(base_url=origin, timeout=30) as client:
        for locale, questions in QUESTIONS.items():
            for mode in ("lexical", "semantic", "hybrid"):
                ranks = []
                times = []
                for question, (_, target) in zip(questions, CASES, strict=True):
                    start = time.perf_counter()
                    response = client.get(
                        "/api/v1/search/ranked",
                        params={
                            "q": question,
                            "source": "arxiv",
                            "mode": mode,
                            "limit": 10,
                            "public_view": "true",
                        },
                    )
                    response.raise_for_status()
                    result = response.json()
                    times.append((time.perf_counter() - start) * 1000)
                    ids = [hit["document"]["external_id"] for hit in result["hits"]]
                    ranks.append(ids.index(target) + 1 if target in ids else None)
                rows.append(
                    dict(
                        locale=locale,
                        mode=mode,
                        ranks=ranks,
                        hits=sum(r is not None for r in ranks),
                        mrr=round(sum(1 / r for r in ranks if r) / len(ranks), 3),
                        median_ms=round(statistics.median(times), 1),
                    )
                )
    return dict(
        measured=datetime.now(UTC).isoformat(),
        corpus=result["eligible"],
        embedded=result["indexed"],
        model=result["model"],
        questions=QUESTIONS,
        targets=[t for _, t in CASES],
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(measure(args.origin), ensure_ascii=False, indent=2) + "\n"
    )
