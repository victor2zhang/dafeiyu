"""把一轮对话里两个模型收到的 prompt 与返回全部打印出来，写进一份 markdown。

用法：
  python debug_turn.py
产出：
  v2/data/debug-trace.md
"""

import json
import os
import pathlib
import time

HERE = pathlib.Path(__file__).resolve().parent
os.environ["V2_DB_PATH"] = str(HERE / "data" / "debug.db")

import sys
sys.path.insert(0, str(HERE))

from fish import config, llm, memory, prompts, render, state as state_mod  # noqa: E402
from fish.store import Store  # noqa: E402

DB = pathlib.Path(config.DB_PATH)
if DB.exists():
    DB.unlink()

st = Store()
out = ["# v2 调试追踪", "", f"对话模型：`{config.CHAT_MODEL}` · 解析模型：`{config.STATE_MODEL}`", ""]


def block(title, body):
    out.append(f"## {title}")
    out.append("```")
    out.append(str(body).strip())
    out.append("```")
    out.append("")


MESSAGES = [
    "你好啊，我下班了",
    "今天被领导骂了一顿，烦死了",
    "算了不说了，你陪我待会儿吧",
]

for idx, msg in enumerate(MESSAGES, 1):
    out.append(f"---\n\n# 第 {idx} 轮")
    out.append("")
    out.append(f"**你说**：{msg}")
    out.append("")

    st.add_event("user", msg)
    before = st.get_state()

    # ---------- 快估 ----------
    fast_sys = prompts.state_engine()
    fast_user = prompts.fast_user_prompt(before, msg)
    block(f"第{idx}轮 · 快估 · system", fast_sys)
    block(f"第{idx}轮 · 快估 · user", fast_user)

    r = llm.chat(
        [{"role": "system", "content": fast_sys}, {"role": "user", "content": fast_user}],
        model=config.FAST_MODEL, max_tokens=60, temperature=0.2,
    )
    st.log_cost(r["model"], r["in"], r["out"], "fast")
    block(f"第{idx}轮 · 快估 · 返回", f"{r['text']}\n\n（in {r['in']} / out {r['out']}）")

    fast_vals = llm.extract_json(r["text"]) or {}
    fast_vals = {k: v for k, v in fast_vals.items() if isinstance(v, (int, float))}
    after_fast, _ = state_mod.apply_delta(before, fast_vals, kind="fast")
    st.save_state(after_fast)

    # ---------- 对话 ----------
    events = st.recent_events()
    mems = memory.retrieve(st.all_memories(), msg)
    chat_sys = prompts.chat_system(after_fast, mems, events, after_fast.get("capabilities"))
    block(f"第{idx}轮 · 对话 · system", chat_sys)
    block(f"第{idx}轮 · 对话 · user", msg)

    rc = llm.chat_text(
        [{"role": "system", "content": chat_sys}, {"role": "user", "content": msg}],
        model=config.CHAT_MODEL, max_tokens=900, temperature=1.05,
    )
    st.log_cost(rc["model"], rc["in"], rc["out"], "chat")
    if not rc["text"]:
        rc = llm.chat_text(
            [{"role": "system", "content": chat_sys}, {"role": "user", "content": msg}],
            model=config.FAST_MODEL, max_tokens=300, temperature=1.05,
        )
        st.log_cost(rc["model"], rc["in"], rc["out"], "chat-fallback")
    block(
        f"第{idx}轮 · 对话 · 返回",
        f"{rc['text']}\n\n（in {rc['in']} / out {rc['out']} / 思考 {len(rc.get('reasoning') or '')} 字 / "
        f"finish {rc.get('finish')} / 尝试 {rc.get('attempts')} 次）",
    )
    st.add_event("fish", rc["text"] or "……")

    # ---------- 慢校（同步执行，方便抓取） ----------
    slow_sys = prompts.state_engine()
    slow_user = prompts.state_user_prompt(after_fast, [msg], rc["text"])
    block(f"第{idx}轮 · 慢校 · user", slow_user)

    rs = llm.chat(
        [{"role": "system", "content": slow_sys}, {"role": "user", "content": slow_user}],
        model=config.STATE_MODEL, max_tokens=600, temperature=0.3,
    )
    st.log_cost(rs["model"], rs["in"], rs["out"], "slow")
    block(f"第{idx}轮 · 慢校 · 返回", f"{rs['text']}\n\n（in {rs['in']} / out {rs['out']}）")

    data = llm.extract_json(rs["text"]) or {}
    after_slow, clamped = state_mod.apply_delta(after_fast, data, kind="slow")
    if data.get("inner_state"):
        after_slow["inner_state"] = str(data["inner_state"])[:200]

    raw = [msg, rc["text"]]
    kept, dropped = [], []
    for f in data.get("facts") or []:
        if not isinstance(f, dict):
            continue
        content = str(f.get("content") or "").strip()
        ev = str(f.get("evidence") or "").strip()
        if content and state_mod.check_evidence(ev, raw):
            kept.append(f)
            st.add_memory(f.get("kind") or "fact", content, ev, 0.55)
        else:
            dropped.append(f)

    st.save_state(after_slow)
    st.log_state(before, after_slow, str(data.get("reason") or ""), kept, clamped)

    block(f"第{idx}轮 · 守门结果", json.dumps({
        "before": {k: round(float(before.get(k) or 0), 2) for k in
                   ("joy", "trust", "arousal", "fatigue", "grievance", "mood")},
        "after": {k: round(float(after_slow.get(k) or 0), 2) for k in
                  ("joy", "trust", "arousal", "fatigue", "grievance", "mood")},
        "关系": {k: round(float(after_slow.get(k) or 0), 1) for k in
                 ("intimacy", "passion", "commitment")},
        "钳制": clamped,
        "入库事实": kept,
        "丢弃事实": dropped,
    }, ensure_ascii=False, indent=2))

    time.sleep(0.5)

out.append("---\n\n# 最终状态\n")
out.append("```")
out.append(render.format_state(st.get_state()))
out.append(f"（心里：{st.get_state().get('inner_state')}）")
out.append("```\n")
out.append(f"总花费：${st.month_cost():.5f}")

path = HERE / "data" / "debug-trace.md"
path.write_text("\n".join(out), encoding="utf-8")
print(f"已写入 {path}")
print(f"总花费 ${st.month_cost():.5f}")
