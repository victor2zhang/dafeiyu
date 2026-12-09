"""记忆检索。朴素打分：重要度 × 新鲜度 × 关键词命中。"""

import math
from datetime import datetime

from . import config


def _parse(ts: str):
    dt = datetime.fromisoformat(ts)
    return dt if dt.tzinfo else dt.astimezone()


def _age_days(ts: str) -> float:
    try:
        return max(0.0, (datetime.now().astimezone() - _parse(ts)).total_seconds() / 86400)
    except (ValueError, TypeError):
        return 999.0


def _overlap(query: str, content: str) -> float:
    q = set(query)
    c = set(content)
    if not q or not c:
        return 0.0
    return len(q & c) / len(q)


def retrieve(memories, query: str, k: int = config.MEMORY_TOP_K):
    scored = []
    for m in memories:
        importance = float(m["importance"] or 0.5)
        recency = math.exp(-_age_days(m["last_seen"]) / 30)
        hit = _overlap(query, m["content"])
        score = 0.5 * importance + 0.3 * recency + 0.4 * hit
        scored.append((score, m))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [m for score, m in scored if score > 0.35][:k]
