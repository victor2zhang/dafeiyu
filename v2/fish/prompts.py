"""组装两个模型各自的 prompt。"""

import pathlib
from datetime import datetime

from . import config, llm, render

PROMPTS = config.V2 / "prompts"


def _read(name: str) -> str:
    p = PROMPTS / name
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def identity(name: str | None = None) -> str:
    """名字是变量，不写死在文件里。"""
    text = _read("identity.md")
    return text.replace("{{NAME}}", name or "还没起名字的那个")


def voice() -> str:
    return _read("voice.md")


def limits(capabilities: list[str]) -> str:
    """她能做什么由能力清单决定；做不到的也从清单推。"""
    known = {
        "看图": "看不到图片，只能说看不到，不要编",
        "看视频": "看不了视频",
        "语音": "听不了语音、也发不了语音",
        "上网": "不能自己上网，只能靠对方告诉你",
    }
    missing = [v for k, v in known.items() if k not in capabilities]
    return "\n".join(f"- {m}" for m in missing)


def state_engine() -> str:
    return _read("state_engine.md")


def fast_engine() -> str:
    """快估用的精简版，别把完整心理学塞进去。"""
    return _read("fast_engine.md")


def _hhmm(ts: str) -> str:
    try:
        return datetime.fromisoformat(ts).strftime("%H:%M")
    except ValueError:
        return "??:??"


def gap_text(prev_ts: str, ts: str) -> str | None:
    try:
        a, b = datetime.fromisoformat(prev_ts), datetime.fromisoformat(ts)
    except ValueError:
        return None
    minutes = (b - a).total_seconds() / 60
    if minutes < 30:
        return None
    if minutes < 90:
        return f"—— 间隔 {int(minutes)} 分钟 ——"
    if minutes < 60 * 24:
        return f"—— 间隔 {minutes / 60:.1f} 小时 ——"
    return f"—— 间隔 {minutes / 1440:.1f} 天 ——"


def history_lines(events) -> list[str]:
    out = []
    prev_ts = None
    for e in events:
        if prev_ts:
            gap = gap_text(prev_ts, e["ts"])
            if gap:
                out.append(gap)
        who = "他" if e["role"] == "user" else "你"
        out.append(f"[{_hhmm(e['ts'])}] {who}：{e['text']}")
        prev_ts = e["ts"]
    return out


def chat_system(state: dict, memories, events, capabilities,
                digests=None, diary=None, budget=None, gate=None, promises=None) -> str:
    parts = [identity(state.get("name")), voice()]

    # 状态描述优先用「状态模型写的那段」，没有才退回固定分档
    if state.get("state_text"):
        block = state["state_text"].strip()
    else:
        block = render.format_state(state)
    parts.append("# 你此刻\n" + block)

    if state.get("inner_state"):
        parts.append(f"（你心里：{state['inner_state']}）")

    # 状态给行为开一扇门：不用写台词，只告诉她现在可以怎么样
    nudges = []
    if float(state.get("grievance") or 0) >= 0.5:
        nudges.append("你现在有点不痛快，不用哄他，可以拒绝、可以说不想")
    if float(state.get("trust") or 0) < 0.25:
        nudges.append("你还没那么信他，别急着掏心窝子")
    if float(state.get("fatigue") or 0) >= 0.8:
        nudges.append("你很累了，话少一点，早点收场")
    if float(state.get("joy") or 0) >= 0.85:
        nudges.append("你现在心情很好，可以主动一点")
    if gate:
        nudges.append(gate)
    if nudges:
        parts.append("# 你现在\n" + "\n".join(f"- {n}" for n in nudges))

    caps = "、".join(capabilities or ["聊天"])
    parts.append(f"# 你会的事\n{caps}")

    lim = limits(capabilities)
    if lim:
        parts.append(f"# 你做不到的事\n{lim}")

    if memories:
        lines = []
        for m in memories:
            suffix = f"（模式 ×{m['count']}）" if m["kind"] == "pattern" else ""
            lines.append(f"· {m['content']}{suffix}")
        parts.append("# 你记得\n" + "\n".join(lines))

    if diary:
        parts.append(f"# 昨天你写的\n{diary.strip()}")

    if promises:
        lines = [f"· {m['content']}（{m['age']} 天前说的）" for m in promises]
        parts.append("# 他答应过但还没做的\n" + "\n".join(lines))

    if digests:
        parts.append("# 今天早些时候\n" + "\n".join(d["text"].strip() for d in digests))

    # 历史按预算从新往旧装
    head = "\n\n".join(parts)
    limit = budget or config.TOKEN_BUDGET
    used = llm.estimate_tokens(head) + 200  # 200 给即将到来的那句
    lines: list[str] = []
    prev_ts = None
    for e in reversed(events):
        if prev_ts:
            gap = gap_text(e["ts"], prev_ts)
            if gap:
                block_line = ("\n" + gap)
            else:
                block_line = ""
        else:
            block_line = ""
        who = "他" if e["role"] == "user" else "你"
        line = f"[{_hhmm(e['ts'])}] {who}：{e['text']}{block_line}"
        cost = llm.estimate_tokens(line) + 1
        if used + cost > limit and len(lines) >= 4:
            break
        used += cost
        lines.append(line)
        prev_ts = e["ts"]

    if lines:
        parts.append("# 最近的对话\n" + "\n".join(reversed(lines)))

    return "\n\n".join(parts)


def state_user_prompt(state: dict, raw_texts: list[str], her_reply: str,
                      promises=None) -> str:
    vals = {
        k: round(float(state.get(k) or 0), 3)
        for k in ("joy", "trust", "arousal", "fatigue", "grievance", "mood")
    }
    rel = {k: round(float(state.get(k) or 0), 1) for k in ("intimacy", "passion", "commitment")}
    lines = [f"【旧状态】\n{vals}\n{rel}", ""]

    if promises:
        lines.append("【他答应过但还没做的】")
        for m in promises:
            lines.append(f"· {m['content']}（{m['age']} 天前说的）")
        lines.append("")

    lines.append("【刚才发生的事】")
    for t in raw_texts:
        lines.append(f"他：{t}")
    if her_reply:
        lines.append(f"她：{her_reply}")
    return "\n".join(lines)


def fast_user_prompt(state: dict, text: str) -> str:
    vals = {k: round(float(state.get(k) or 0), 3) for k in
            ("joy", "trust", "arousal", "fatigue", "grievance", "mood")}
    return (
        f"【当前状态】{vals}\n【他说】{text}\n\n"
        "输出一行 JSON，route 放最前面，后面跟 5 个情绪轴的目标值（0~1）。不要理由。\n"
        '格式：{"route":"...","joy":0.1,"trust":0.2,"arousal":0.1,"fatigue":0.3,"grievance":0.0}\n'
        "\n"
        "route 规则：\n"
        '- 负面情绪强烈（被骂、被甩、亲人去世、吵架、崩溃、绝望）→ "deep"\n'
        '- 关系话题（喜欢你、我们算什么、要不要在一起）或需要斟酌的话 → "deep"\n'
        '- 其余（寒暄、日常、玩笑）→ "fast"\n'
        "\n"
        "例子：\n"
        '{"route":"fast","joy":0.1,"trust":0.1,"arousal":0.1,"fatigue":0.0,"grievance":0.0}   ← 在吗\n'
        '{"route":"deep","joy":0.0,"trust":0.1,"arousal":0.0,"fatigue":0.2,"grievance":0.4}   ← 被领导骂了一顿，烦死了\n'
        '{"route":"deep","joy":-0.2,"trust":0.1,"arousal":0.0,"fatigue":0.3,"grievance":0.5} ← 我奶奶去世了'
    )
