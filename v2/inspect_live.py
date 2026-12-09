import sqlite3
import sys

sys.path.insert(0, "/opt/dafeiyu-v2")
from fish import render  # noqa: E402

db = sqlite3.connect("/opt/dafeiyu-v2/data/v2.db")
db.row_factory = sqlite3.Row


def q(sql, *a):
    try:
        return db.execute(sql, a).fetchall()
    except sqlite3.OperationalError:
        return []


n_ev = (q("SELECT COUNT(*) c FROM events") or [{"c": 0}])[0]["c"]
n_mem = (q("SELECT COUNT(*) c FROM memories") or [{"c": 0}])[0]["c"]
n_dig = (q("SELECT COUNT(*) c FROM digests") or [{"c": 0}])[0]["c"]
print(f"事件 {n_ev} · 记忆 {n_mem} · 摘要 {n_dig}")

row = q("SELECT * FROM state WHERE id = 1")
if row:
    print()
    print(render.format_state(dict(row[0])))
    print("内心念头：", row[0]["inner_state"] or "（空）")
    print("状态描述：", row[0]["state_text"] or "（空）")
    print("名字：", row[0]["name"] or "（还没起）")

print()
print("=== 记忆 ===")
for m in q("SELECT kind, content, count, importance, evidence FROM memories ORDER BY id"):
    print(f"[{m['kind']:10}] x{m['count']} imp={m['importance']:.2f}  {m['content']}")
    print(f"           证据：{m['evidence'][:50]}")

print()
print("=== 最近 20 条事件 ===")
for e in q("SELECT ts, role, text FROM events ORDER BY id DESC LIMIT 20")[::-1]:
    who = "他" if e["role"] == "user" else "她"
    print(f"[{e['ts'][11:16]}] {who}：{e['text'][:60]}")

print()
print("=== 最近 3 次状态变化 ===")
for r in q("SELECT ts, reason, clamped, evidence FROM state_log ORDER BY id DESC LIMIT 3"):
    print(f"[{r['ts'][11:16]}] {r['reason'][:100]}")
    print(f"   钳制：{r['clamped']}")

print()
print("=== 花费 ===")
for r in q("SELECT purpose, COUNT(*) n, SUM(in_tok) i, SUM(out_tok) o, ROUND(SUM(cost),5) c "
           "FROM ledger GROUP BY purpose"):
    print(f"  {r['purpose']:12} {r['n']:3} 次  in {r['i']:6}  out {r['o']:5}  ${r['c']}")
tot = q("SELECT ROUND(SUM(cost),5) c FROM ledger")
print("  合计 $", tot[0]["c"] if tot else 0)
