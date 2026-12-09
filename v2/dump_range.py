import sqlite3

db = sqlite3.connect("/opt/dafeiyu-v2/data/v2.db")
db.row_factory = sqlite3.Row
rows = db.execute(
    "SELECT ts, role, text FROM events WHERE ts >= '2026-12-09T20:30' ORDER BY id"
).fetchall()
for e in rows:
    who = "他" if e["role"] == "user" else "她"
    print(f"[{e['ts'][11:16]}] {who}：{e['text']}")
    print()
