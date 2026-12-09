"""亲密举动的接受度：连续概率，不是断崖。

接受度 = (亲密 - 门槛) / 20 + 随机扰动，钳到 0~1。
"""

import random

from . import config

# 门槛越低越容易答应；按亲密度（0~100）算
ACTIONS = [
    ("牵手", 20, ("牵手", "手给我", "拉着我", "牵")),
    ("摸头", 25, ("摸头", "摸摸头", "揉头", "拍头")),
    ("梳头", 30, ("梳头", "梳一梳", "帮我梳")),
    ("抱", 35, ("抱", "搂", "靠过来")),
    ("摸耳朵", 45, ("耳朵", "摸耳")),
    ("揉尾巴", 55, ("尾巴",)),
    ("亲", 60, ("亲", "吻")),
    ("更亲密", 80, ("脱", "衣服", "上床", "那种事")),
]


# 这些词里含"抱""亲"但不表示要求
EXCLUDE = ("抱歉", "抱不平", "母亲", "父亲", "亲戚", "亲爱", "亲切", "亲手", "亲口",
           "牵动", "牵扯")


def detect_action(text: str):
    """看这句话里有没有在要求一个具体动作。返回 (名字, 门槛) 或 None。"""
    clean = text
    for w in EXCLUDE:
        clean = clean.replace(w, "")
    for name, threshold, words in reversed(ACTIONS):   # 先匹配门槛高的
        if any(w in clean for w in words):
            return name, threshold
    return None


def acceptance(state: dict, threshold: float) -> float:
    intimacy = float(state.get("intimacy") or 0)
    raw = (intimacy - threshold) / 20 + random.uniform(-0.15, 0.15)
    return max(0.0, min(1.0, raw))


def gate_text(accept: float) -> str:
    if accept < 0.3:
        return ("他提的这个，你现在不太愿意（关系还没到）。"
                "但要是他正难过、害怕、或者要走了，抱一下是安慰不是亲密，可以破例")
    if accept < 0.7:
        return "他提的这个，你有点犹豫。他要是给了个动人的理由，可以松口"
    return "他提的这个，你愿意"


def evaluate(state: dict, text: str):
    """返回 (动作名, 接受度, 许可文本) 或 None。"""
    hit = detect_action(text)
    if not hit:
        return None
    name, threshold = hit
    a = acceptance(state, threshold)
    return name, a, gate_text(a)
