"""Small, inspectable multilingual vocabulary for searching English metadata."""

TERMS = {
    "agent": ("智能体", "エージェント"),
    "long-term memory": ("长期记忆", "長期記憶"),
    "retrieval augmented generation": ("检索增强生成", "検索拡張生成"),
    "multimodal": ("多模态", "マルチモーダル"),
    "language model": ("语言模型", "言語モデル"),
    "robotics": ("机器人", "ロボティクス", "ロボット"),
    "diffusion": ("扩散", "拡散"),
    "reinforcement learning": ("强化学习", "強化学習"),
    "evaluation": ("评估", "評価"),
    "inference": ("推理", "推論"),
    "reasoning": ("推理能力", "推論能力"),
    "speech": ("语音", "音声"),
    "open source": ("开源", "オープンソース"),
    "graph": ("图结构", "グラフ"),
    "synthetic data": ("合成数据", "合成データ"),
    "document": ("文档", "文書"),
    "vision": ("视觉", "視覚"),
}


def expand(query):
    words = [
        term
        for term, aliases in TERMS.items()
        if any(alias in query for alias in aliases)
    ]
    return query + " " + " ".join(words) if words else query
