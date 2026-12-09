"""跑几条消息，把三个模型的提示词与返回按层次记下来。

输出：v2/data/trace.txt（纯文本，不用 markdown）
"""

import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
os.environ["V2_DB_PATH"] = str(HERE / "data" / "trace.db")
sys.path.insert(0, str(HERE))

from fish import config, llm, memory, prompts, render, state as state_mod  # noqa: E402
from fish import store as store_mod  # noqa: E402
from fish.turn import Fish as T_Fish  # noqa: E402

db = pathlib.Path(config.DB_PATH)
if db.exists():
    db.unlink()

st = store_mod.Store()
lines = []


def w(s=""):
    lines.append(s)


def section(title):
    w()
    w("-" * 68)
    w(title)
    w("-" * 68)


def msgdump(messages):
    for m in messages:
        w(f"[{m['role']}]")
        w(m["content"])
        w("")


MESSAGES = [
    "在吗",
    "我回来了，今天加班到十点",
    "被领导骂了一顿，烦死了",
    "你陪我待会儿吧",
    "晚安",
]

w("大肥鱼 v2 · 对话追踪")
w(f"对话模型 {config.CHAT_MODEL} / 快速对话 {config.FAST_CHAT_MODEL} / 解析 {config.STATE_MODEL}")

for i, msg in enumerate(MESSAGES, 1):
    w()
    w("#" * 68)
    w(f"#{i}  你：{msg}")
    w("#" * 68)

    st.add_event("user", msg)
    before = st.get_state()
    before = state_mod.decay(before, before.get("last_active"))

    # ---------- 快估 ----------
    fast_msgs = [
        {"role": "system", "content": prompts.state_engine()},
        {"role": "user", "content": prompts.fast_user_prompt(before, msg)},
    ]
    section("快估模型 · 提示词")
    msgdump(fast_msgs)

    t0 = time.time()
    rf = llm.chat(fast_msgs, model=config.FAST_MODEL, max_tokens=160, temperature=0.2)
    dt_fast = time.time() - t0
    st.log_cost(rf["model"], rf["in"], rf["out"], "fast")

    section("快估模型 · 返回")
    w(rf["text"])
    w(f"(in {rf['in']} / out {rf['out']} / {dt_fast:.1f}s)")

    data = llm.extract_json(rf["text"]) or {}
    route = data.pop("route", "fast") if isinstance(data, dict) else "fast"
    vals = {k: v for k, v in data.items() if isinstance(v, (int, float))}
    after_fast, _ = state_mod.apply_delta(before, vals, kind="fast")
    st.save_state(after_fast)

    # ---------- 对话 ----------
    deep = route == "deep" and len(msg) >= 4
    model = config.CHAT_MODEL if deep else config.FAST_CHAT_MODEL
    budget = config.DEEP_MAX_TOKENS if deep else config.CHAT_MAX_TOKENS

    mems = memory.retrieve(st.all_memories(), msg)
    chat_sys = prompts.chat_system(after_fast, mems, st.recent_events(), after_fast.get("capabilities"))
    chat_msgs = [
        {"role": "system", "content": chat_sys},
        {"role": "user", "content": msg},
    ]
    section(f"对话模型 · 提示词   [路由 {route} → {model}]")
    msgdump(chat_msgs)

    t0 = time.time()
    rc = llm.chat_text(chat_msgs, model=model, max_tokens=budget, temperature=1.05,
                       attempts=1 if deep else 2)
    dt_chat = time.time() - t0
    st.log_cost(rc["model"], rc["in"], rc["out"], "chat-deep" if deep else "chat-fast")

    if not rc["text"] and deep:
        rc = llm.chat_text(chat_msgs, model=config.FAST_CHAT_MODEL,
                           max_tokens=config.CHAT_MAX_TOKENS, temperature=1.05)
        st.log_cost(rc["model"], rc["in"], rc["out"], "chat-fallback")

    if rc["text"] and llm.looks_broken(rc["text"]):
        cleaned = llm.strip_leak(rc["text"])
        rc["text"] = cleaned if len(cleaned) >= 4 else ""
        if not rc["text"]:
            rc = llm.chat_text(chat_msgs, model=config.FAST_CHAT_MODEL,
                               max_tokens=config.CHAT_MAX_TOKENS, temperature=0.9,
                               attempts=1)
            st.log_cost(rc["model"], rc["in"], rc["out"], "chat-retry")

    section("对话模型 · 返回")
    w(rc["text"] or "（空）")
    w(f"(in {rc['in']} / out {rc['out']} / {dt_chat:.1f}s / finish {rc.get('finish')})")
    st.add_event("fish", rc["text"] or "……")

    # ---------- 慢校（同步） ----------
    slow_msgs = [
        {"role": "system", "content": prompts.state_engine()},
        {"role": "user", "content": prompts.state_user_prompt(after_fast, [msg], rc["text"])},
    ]
    section("慢校模型 · 提示词")
    msgdump(slow_msgs)

    t0 = time.time()
    rs = llm.chat(slow_msgs, model=config.STATE_MODEL, max_tokens=700, temperature=0.3)
    dt_slow = time.time() - t0
    st.log_cost(rs["model"], rs["in"], rs["out"], "slow")

    section("慢校模型 · 返回")
    w(rs["text"])
    w(f"(in {rs['in']} / out {rs['out']} / {dt_slow:.1f}s)")

    data = llm.extract_json(rs["text"]) or {}
    after, clamped = state_mod.apply_delta(after_fast, data, kind="slow")
    if data.get("inner_state"):
        after["inner_state"] = str(data["inner_state"])[:200]
    if data.get("state_text"):
        after["state_text"] = str(data["state_text"])[:300]

    kept, dropped = [], []
    fish = T_Fish(st)
    for f in data.get("facts") or []:
        if not isinstance(f, dict):
            continue
        content = str(f.get("content") or "").strip()
        ev = str(f.get("evidence") or "").strip()
        if content and state_mod.check_evidence(ev, [msg, rc["text"]]):
            kept.append(content)
            fish._upsert_memory(content, ev, f.get("kind") or "fact",
                                float(f.get("importance") or 0.55))
        else:
            dropped.append(content)

    st.save_state(after)
    st.log_state(before, after, str(data.get("reason") or ""), kept, clamped)

    section("守门与写库")
    w(f"钳制：{clamped or '无'}")
    w(f"入库：{kept or '无'}")
    w(f"丢弃（无证据）：{dropped or '无'}")
    w(f"她此刻：{after.get('state_text') or render.format_state(after)}")
    w(f"下一轮她看到的内心念头：{after.get('inner_state') or '（空）'}")

w()
w("=" * 68)
w(f"总花费 ${st.month_cost():.5f}")
p = HERE / "data" / "trace.txt"
p.write_text("\n".join(lines), encoding="utf-8")
print(f"写入 {p}（{len(lines)} 行），花费 ${st.month_cost():.5f}")
