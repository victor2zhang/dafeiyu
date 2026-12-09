import sqlite3
from datetime import datetime

db = sqlite3.connect("/opt/dafeiyu-v2/data/v2.db")
db.row_factory = sqlite3.Row
rows = db.execute("SELECT id, ts, text FROM events WHERE role='user' ORDER BY id").fetchall()

print("相邻两条用户消息的间隔：")
prev = None
for r in rows:
    t = datetime.fromisoformat(r["ts"])
    if prev:
        gap = (t - prev[0]).total_seconds()
        flag = "  ← 1.2s 内，会被合并" if gap <= 1.2 else ""
        print(f"  {gap:6.1f}s  {r['text'][:24]!r}{flag}")
    else:
        print(f"  {'':6}  {r['text'][:24]!r}")
    prev = (t, r["text"])
