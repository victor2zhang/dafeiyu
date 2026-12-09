"""命令行入口：本地调试用。

用法：
  python run.py            # 交互
  python run.py --stats    # 看状态与花费
  python run.py --reset    # 清空
"""

import queue
import sys
import threading
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))

from fish import config, store as store_mod, turn as turn_mod, render  # noqa: E402


def stats(st):
    s = st.get_state()
    print(render.format_state(s))
    if s.get("inner_state"):
        print(f"（心里：{s['inner_state']}）")
    print(f"名字：{s.get('name') or '（还没起）'}  能力：{', '.join(s.get('capabilities') or [])}")
    print(f"本月已花：${st.month_cost():.4f} / $10.00")
    n_ev = st.db.execute("SELECT COUNT(*) c FROM events").fetchone()["c"]
    n_mem = st.db.execute("SELECT COUNT(*) c FROM memories").fetchone()["c"]
    print(f"事件 {n_ev} · 记忆 {n_mem}")


def reset(st):
    for t in ("events", "memories", "state_log", "ledger"):
        st.db.execute(f"DELETE FROM {t}")
    st.db.execute("UPDATE state SET joy=0,trust=0,arousal=0,fatigue=0,grievance=0,mood=0,"
                  "intimacy=0,passion=0,commitment=0,inner_state='',name=NULL,"
                  "capabilities='[\"聊天\"]',last_active=NULL WHERE id=1")
    st.db.commit()
    print("已清空")


def main():
    st = store_mod.Store()
    if "--stats" in sys.argv:
        stats(st)
        return
    if "--reset" in sys.argv:
        reset(st)
        return

    fish = turn_mod.Fish(st)
    from fish.jobs import start_jobs
    start_jobs(st, verbose=True)

    q: queue.Queue[str] = queue.Queue()

    def reader():
        for line in sys.stdin:
            line = line.rstrip("\n")
            if line.strip():
                q.put(line)

    threading.Thread(target=reader, daemon=True).start()
    print("（输入内容，Ctrl+C 退出。连发多条会合并成一次回复。）\n")

    while True:
        try:
            first = q.get()
        except KeyboardInterrupt:
            break
        batch = [first]
        deadline = time.time() + config.MERGE_WINDOW_S
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                break
            try:
                batch.append(q.get(timeout=remaining))
                deadline = time.time() + config.MERGE_WINDOW_S
            except queue.Empty:
                break

        cmds = [b for b in batch if b.startswith("/")]
        batch = [b for b in batch if not b.startswith("/")]

        if batch:
            segs = fish.handle(batch)
            for i, s in enumerate(segs):
                if i:
                    time.sleep(0.5)
                print(f"她> {s}", flush=True)

        for cmd in cmds:
            if cmd == "/exit":
                fish.join_pending(30)
                return
            if cmd == "/stats":
                stats(st)
            elif cmd == "/state":
                print(render.format_state(st.get_state()), flush=True)


if __name__ == "__main__":
    main()
