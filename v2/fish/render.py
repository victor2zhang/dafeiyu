"""把数值排版成她看得懂的文字。只做排版，不做理解。"""

from . import config

# 封闭词表：这里的词是唯一允许出现的强度描述
LEVELS = [
    (0.10, "几乎没有"),
    (0.30, "一点"),
    (0.50, "有些"),
    (0.70, "明显"),
    (0.90, "很强"),
    (1.01, "满"),
]

EMOTION_LABELS = {
    "joy": "愉悦",
    "trust": "信任",
    "arousal": "兴奋",
    "fatigue": "疲惫",
    "grievance": "委屈",
}

RELATION_LABELS = {
    "intimacy": "亲密",
    "passion": "激情",
    "commitment": "承诺",
}


def level(v: float) -> str:
    for upper, word in LEVELS:
        if v < upper:
            return word
    return "满"


def mood_phrase(v: float) -> str:
    if v <= -0.5:
        return "很低"
    if v <= -0.15:
        return "偏低"
    if v < 0.15:
        return "平稳"
    if v < 0.5:
        return "偏好"
    return "很好"


def stage(intimacy: float) -> str:
    if intimacy < 20:
        return "陌生"
    if intimacy < 45:
        return "眼熟"
    if intimacy < 70:
        return "熟络"
    if intimacy < 90:
        return "亲近"
    return "依赖"


def format_state(s: dict) -> str:
    parts = []
    for key, label in EMOTION_LABELS.items():
        v = float(s.get(key) or 0.0)
        if v >= config.RENDER_ANCHOR_THRESHOLD:
            parts.append(f"{label} {v:.2f}（{level(v)}）")
        else:
            parts.append(f"{label} {v:.2f}")

    mood = float(s.get("mood") or 0.0)
    rel = " · ".join(
        f"{label} {float(s.get(k) or 0):.0f}/100" for k, label in RELATION_LABELS.items()
    )

    lines = [
        " · ".join(parts[:3]),
        " · ".join(parts[3:]),
        f"心境 {mood:+.2f}（{mood_phrase(mood)}）",
        rel,
        f"阶段：{stage(float(s.get('intimacy') or 0))} · 依恋：{s.get('attachment') or '安全型'}",
    ]
    return "\n".join(lines)
