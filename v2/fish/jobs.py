"""后台任务：滚动摘要、日记。"""

import threading
import time
from datetime import datetime, timedelta

from . import config, llm


SUMMARY_SYS = """你把一段对话压成简短的记事。

要求：
- 2–3 句，只写「发生了什么」
- 不评价、不抒情、不总结意义
- 用第三人称：他做了什么、她做了什么
- 只写这段里真实出现的，不要编"""

DIARY_SYS = """你用第一人称写今天的日记。

要求：
- 3–4 句，口语，像自己写给自己看
- 写你注意到的事、你的心情怎么变的
- 不罗列条目、不写成报告
- 不提「用户」「对话」「消息」这类词
- 只写真实发生过的"""


def rolling_summary(store, events=None, verbose=True):
    """把一段事件压成一条 digest。events 为空时取上次摘要之后的全部。"""
    if events is None:
        since = store.last_digest_event()
        events = store.events_since(since, limit=500)
    if len(events) < 6:
        return None

    lines = [f"{'他' if e['role'] == 'user' else '她'}：{e['text']}" for e in events]
    try:
        r = llm.chat_text(
            [
                {"role": "system", "content": SUMMARY_SYS},
                {"role": "user", "content": "\n".join(lines)},
            ],
            model=config.FAST_MODEL,
            max_tokens=300,
            temperature=0.4,
            attempts=1,
        )
    except llm.LlmError as e:
        if verbose:
            print(f"[滚动摘要失败] {e}")
        return None

    store.log_cost(r["model"], r["in"], r["out"], "summary")
    text = (r["text"] or "").strip()
    if not text:
        return None
    store.add_digest("rolling", text, events[0]["id"], events[-1]["id"])
    if verbose:
        print(f"[滚动摘要] {text[:60]}…")
    return text


def ensure_budget(store, budget, base_tokens=600, fill=0.7, verbose=True):
    """保证「未总结的上文」装得进预算：装不下就把最旧的一段先压成摘要。"""
    for _ in range(6):
        since = store.last_digest_event()
        events = store.events_since(since, limit=500)
        if not events:
            return
        tokens = sum(llm.estimate_tokens(e["text"]) + 8 for e in events)
        if base_tokens + tokens <= budget * fill:
            return
        k = max(10, len(events) // 2)
        chunk = events[:k]
        if verbose:
            print(f"[预算] 未总结 {tokens} token 超过 {int(budget * fill)}，先压前 {len(chunk)} 条")
        if not rolling_summary(store, chunk, verbose=verbose):
            return


def maybe_rolling(store, verbose=True):
    """每 50 条用户消息压一次。"""
    n = store.user_message_count()
    if n == 0 or n % config.ROLLING_EVERY:
        return None
    if store.get_kv("last_rolling_at_count") == str(n):
        return None
    store.set_kv("last_rolling_at_count", str(n))
    return rolling_summary(store, verbose=verbose)


def write_diary(store, verbose=True):
    """补写「昨天」的日记，一天一次。"""
    now = datetime.now()
    yesterday = (now - timedelta(days=1)).date()
    key = yesterday.isoformat()
    if store.get_kv("last_diary_day") == key:
        return None

    start = datetime.combine(yesterday, datetime.min.time()).astimezone()
    end = start + timedelta(days=1)
    events = store.events_between(start.isoformat(), end.isoformat())
    if len(events) < 4:
        store.set_kv("last_diary_day", key)
        return None

    lines = [f"{'他' if e['role'] == 'user' else '她'}：{e['text']}" for e in events]
    try:
        r = llm.chat_text(
            [
                {"role": "system", "content": DIARY_SYS},
                {"role": "user", "content": f"（{key}）\n" + "\n".join(lines)},
            ],
            model=config.CHAT_MODEL,
            max_tokens=600,
            temperature=0.8,
            attempts=1,
        )
    except llm.LlmError as e:
        if verbose:
            print(f"[日记失败] {e}")
        return None

    store.log_cost(r["model"], r["in"], r["out"], "diary")
    text = (r["text"] or "").strip()
    if not text:
        return None
    store.add_digest("diary", text, events[0]["id"], events[-1]["id"])
    store.set_kv("last_diary_day", key)
    if verbose:
        print(f"[日记] {key} 写好了")
    return text


def last_diary(store):
    rows = store.recent_digests("diary", 1)
    return rows[0]["text"] if rows else None


def start_jobs(store, verbose=True):
    """每 10 分钟检查一次：日记该写了没有。"""

    def tick():
        while True:
            try:
                now = datetime.now()
                h0, h1 = config.DIARY_HOURS
                if h0 <= now.hour <= h1:
                    write_diary(store, verbose=verbose)
            except Exception as e:  # noqa: BLE001
                if verbose:
                    print(f"[jobs] {e}")
            time.sleep(600)

    t = threading.Thread(target=tick, daemon=True)
    t.start()
    return t
