"""状态的衰减、钳制与应用。守门逻辑都在这。"""

import math
from datetime import datetime

from . import config

EMOTIONS = ["joy", "trust", "arousal", "fatigue", "grievance"]
RELATIONS = ["intimacy", "passion", "commitment"]


def decay(state: dict, last_active: str | None) -> dict:
    """按经过时间衰减情绪与心境。返回新的 state（不落库）。"""
    if not last_active:
        return state
    try:
        t0 = datetime.fromisoformat(last_active)
    except ValueError:
        return state
    hours = (datetime.now(t0.tzinfo) - t0).total_seconds() / 3600
    if hours <= 0:
        return state

    out = dict(state)
    f_emo = 0.5 ** (hours / config.TAU_EMOTION_H)
    f_fatigue = 0.5 ** (hours / config.TAU_FATIGUE_H)
    f_mood = 0.5 ** (hours / (config.TAU_MOOD_D * 24))
    for k in EMOTIONS:
        f = f_fatigue if k == "fatigue" else f_emo
        out[k] = max(0.0, min(1.0, float(out.get(k) or 0) * f))
    out["mood"] = max(-1.0, min(1.0, float(out.get("mood") or 0) * f_mood))
    # 隔了一夜：疲惫散掉，心境也往中间松一点（睡一觉总该缓一些）
    if hours >= 6:
        out["mood"] = float(out["mood"]) * 0.7
    return out


def accrue(state: dict) -> dict:
    """每聊一轮就更累一点；深夜加倍。"""
    now = datetime.now()
    h0, h1 = config.NIGHT_HOURS
    night = now.hour >= h0 or now.hour <= h1
    step = config.FATIGUE_NIGHT if night else config.FATIGUE_PER_TURN
    out = dict(state)
    out["fatigue"] = min(1.0, float(out.get("fatigue") or 0) + step)
    return out


def soft_cap(state: dict) -> dict:
    """愉悦/兴奋冲太高会往回掉：开心到一定程度就那样了。"""
    out = dict(state)
    for k in ("joy", "arousal"):
        v = float(out.get(k) or 0)
        if v > config.SOFT_CAP:
            out[k] = config.SOFT_CAP + (v - config.SOFT_CAP) * (1 - config.SOFT_PULL)
    return out


def _apply_one(before: float, target: float, lo: float, hi: float, cap: float):
    """返回 (新值, 是否被钳制)。"""
    delta = target - before
    clamped = False
    if abs(delta) > cap:
        delta = math.copysign(cap, delta)
        clamped = True
    value = max(lo, min(hi, before + delta))
    return value, clamped


def apply_delta(state: dict, values: dict):
    """把模型给的目标值折算成受钳制的新值（全量：情绪 + 心境 + 关系）。"""
    out = dict(state)
    clamped = []

    for k in EMOTIONS + ["mood"]:
        if k not in values or values[k] is None:
            continue
        lo, hi = (0.0, 1.0) if k in EMOTIONS else (-1.0, 1.0)
        new, c = _apply_one(float(out.get(k) or 0), float(values[k]), lo, hi,
                            config.MAX_EMOTION_DELTA)
        out[k] = new
        if c:
            clamped.append(f"{k}: {float(values[k]):.2f}")

    for k in RELATIONS:
        if k not in values or values[k] is None:
            continue
        new, c = _apply_one(float(out.get(k) or 0), float(values[k]), 0.0, 100.0,
                            config.MAX_RELATION_DELTA)
        out[k] = new
        if c:
            clamped.append(f"{k}: {float(values[k]):.0f}")

    return out, clamped


def check_evidence(evidence: str, raw_texts: list[str]) -> bool:
    """证据必须是原文的片段。"""
    if not evidence:
        return False
    ev = evidence.strip().strip("「」\"'")
    return any(ev and ev in t for t in raw_texts)
