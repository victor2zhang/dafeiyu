"""一轮对话的编排：快估 → 回复 → 异步慢校。"""

import json
import threading

from . import config, jobs, llm, memory, prompts, render, state as state_mod


def segment(text: str, limit: int = 3) -> list[str]:
    parts = [p.strip() for p in text.split("\n") if p.strip()]
    return parts[:limit] or ([text.strip()] if text.strip() else [])


class Fish:
    def __init__(self, store, verbose: bool = True):
        self.store = store
        self.verbose = verbose
        self._lock = threading.Lock()
        self._pending: list[threading.Thread] = []

    def _spawn(self, fn, *args):
        t = threading.Thread(target=fn, args=args, daemon=True)
        t.start()
        self._pending = [x for x in self._pending if x.is_alive()]
        self._pending.append(t)
        return t

    def join_pending(self, timeout: float = 30.0):
        """等后台任务跑完（退出前调用，否则慢校会被杀掉）。"""
        for t in list(self._pending):
            t.join(timeout=timeout)

    # ---------- 快估（顺便决定路由） ----------
    def fast_estimate(self, text: str) -> tuple[dict, str]:
        st = self.store.get_state()
        try:
            r = llm.chat(
                [
                    {"role": "system", "content": prompts.state_engine()},
                    {"role": "user", "content": prompts.fast_user_prompt(st, text)},
                ],
                model=config.FAST_MODEL,
                max_tokens=160,
                temperature=0.2,
            )
        except llm.LlmError as e:
            if self.verbose:
                print(f"[fast-estimate 失败] {e}")
            return {}, "fast"

        self.store.log_cost(r["model"], r["in"], r["out"], "fast")
        data = llm.extract_json(r["text"]) or {}
        route = data.pop("route", "fast") if isinstance(data, dict) else "fast"
        if route not in ("fast", "deep"):
            route = "fast"
        vals = {k: v for k, v in data.items() if isinstance(v, (int, float))}
        return vals, route

    # ---------- 回复 ----------
    def reply(self, texts: list[str]) -> tuple[list[str], str]:
        st = self.store.get_state()
        st = state_mod.decay(st, st.get("last_active"))

        merged = "\n".join(texts)
        fast, route = self.fast_estimate(merged)
        if fast:
            st, _ = state_mod.apply_delta(st, fast, kind="fast")
            self.store.save_state(st)

        # 路由：默认 flash，只有快估说 deep 才上 5.3
        deep = route == "deep" and len(merged) >= 4
        model = config.CHAT_MODEL if deep else config.FAST_CHAT_MODEL
        budget = config.DEEP_MAX_TOKENS if deep else config.CHAT_MAX_TOKENS
        if self.verbose:
            print(f"[路由] {route} → {'deep' if deep else 'fast'} / {model}")

        budget = config.TOKEN_BUDGET_DEEP if deep else config.TOKEN_BUDGET

        # 保证「未总结的上文」装得进预算
        jobs.ensure_budget(self.store, budget, verbose=self.verbose)

        # 未总结的事件全部注入（不再固定 16 条）
        events = self.store.events_since(self.store.last_digest_event(), limit=500)
        mems = memory.retrieve(self.store.all_memories(), merged)

        system = prompts.chat_system(
            st,
            mems,
            events,
            st.get("capabilities"),
            digests=self.store.recent_digests("rolling", config.ROLLING_KEEP),
            diary=jobs.last_diary(self.store),
            budget=budget,
        )
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": merged},
        ]

        try:
            r = llm.chat_text(
                messages,
                model=model,
                max_tokens=budget,
                temperature=1.05,
                attempts=1 if deep else 2,   # deep 不翻倍重试，避免 40 秒
            )
        except llm.LlmError as e:
            return [f"（她没说话：{e}）"], ""
        self.store.log_cost(r["model"], r["in"], r["out"], "chat-deep" if deep else "chat-fast")

        # 兜底：deep 也可能被思考吃光，降级
        if not r["text"] and deep:
            try:
                r = llm.chat_text(messages, model=config.FAST_CHAT_MODEL,
                                  max_tokens=config.CHAT_MAX_TOKENS, temperature=1.05)
                self.store.log_cost(r["model"], r["in"], r["out"], "chat-fallback")
            except llm.LlmError:
                pass

        # 泄漏检测：把 system prompt 复读出来的回复直接当坏样本
        if r["text"] and llm.looks_broken(r["text"]):
            print("[警告] 回复里出现提示词回吐，重试一次")
            cleaned = llm.strip_leak(r["text"])
            if len(cleaned) >= 4:
                r["text"] = cleaned
            else:
                try:
                    r = llm.chat_text(messages, model=config.FAST_CHAT_MODEL,
                                      max_tokens=config.CHAT_MAX_TOKENS,
                                      temperature=0.9, attempts=1)
                    self.store.log_cost(r["model"], r["in"], r["out"], "chat-retry")
                except llm.LlmError:
                    r["text"] = ""

        text = r["text"] or "……"
        if not r["text"]:
            print("[警告] 对话模型连续两次返回空正文")
        self.store.add_event("fish", text)
        self.store.save_state({**st, "last_active": _now()})

        # 每 50 条用户消息，后台压一次摘要
        self._spawn(jobs.maybe_rolling, self.store, self.verbose)

        return segment(text), text

    # ---------- 慢校（后台） ----------
    def slow_update(self, texts: list[str], her_reply: str):
        st = self.store.get_state()
        before = dict(st)
        try:
            r = llm.chat(
                [
                    {"role": "system", "content": prompts.state_engine()},
                    {"role": "user", "content": prompts.state_user_prompt(st, texts, her_reply)},
                ],
                model=config.STATE_MODEL,
                max_tokens=600,
                temperature=0.3,
            )
        except llm.LlmError as e:
            if self.verbose:
                print(f"[slow-update 失败] {e}")
            return

        self.store.log_cost(r["model"], r["in"], r["out"], "slow")
        data = llm.extract_json(r["text"])
        if not isinstance(data, dict):
            return

        after, clamped = state_mod.apply_delta(st, data, kind="slow")

        if data.get("inner_state"):
            after["inner_state"] = str(data["inner_state"])[:200]
        if data.get("state_text"):
            after["state_text"] = str(data["state_text"])[:300]

        # 事实入库（强制证据）
        raw = texts + [her_reply]
        for f in data.get("facts") or []:
            if not isinstance(f, dict):
                continue
            content = str(f.get("content") or "").strip()
            ev = str(f.get("evidence") or "").strip()
            if not content or not state_mod.check_evidence(ev, raw):
                continue
            self._upsert_memory(
                content,
                ev,
                f.get("kind") or "fact",
                float(f.get("importance") or 0.55),
            )

        self.store.save_state(after)
        self.store.log_state(before, after, str(data.get("reason") or ""),
                             data.get("facts") or [], clamped)
        if self.verbose:
            print(f"[慢校] 委屈 {before['grievance']:.2f} → {after['grievance']:.2f}"
                  + (f"（钳制 {clamped}）" if clamped else ""))

    def _upsert_memory(self, content: str, evidence: str, kind: str, importance: float = 0.55):
        if kind not in ("event", "pattern", "fact", "preference", "promise"):
            kind = "fact"

        # 她是主语的行为不算「关于他的记忆」
        if content.startswith(("她", "自己")):
            return

        importance = max(0.2, min(0.95, float(importance or 0.55)))

        existing = self.store.find_similar(kind, content)
        if existing:
            count = int(existing["count"] or 1) + 1
            new_kind = "pattern" if count >= 3 else existing["kind"]
            new_importance = max(float(existing["importance"] or 0.5), importance)
            self.store.bump_memory(existing["id"], count, min(0.95, new_importance + 0.04))
            if new_kind != existing["kind"]:
                self.store.db.execute("UPDATE memories SET kind = ? WHERE id = ?",
                                      (new_kind, existing["id"]))
                self.store.db.commit()
            return
        self.store.add_memory(kind, content, evidence, importance)

    # ---------- 对外 ----------
    def handle(self, texts: list[str]) -> list[str]:
        with self._lock:
            for t in texts:
                self.store.add_event("user", t)
            segs, raw = self.reply(texts)
        self._spawn(self.slow_update, texts, raw)
        return segs


def _now() -> str:
    from datetime import datetime
    return datetime.now().astimezone().isoformat(timespec="seconds")
