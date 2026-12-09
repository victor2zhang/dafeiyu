import sqlite3

db = sqlite3.connect("/opt/dafeiyu-v2/data/v2.db")
db.row_factory = sqlite3.Row

n = db.execute("SELECT COUNT(*) c FROM events").fetchone()["c"]
print(f"线上库：{n} 条事件")

print("\n最后 8 条：")
rows = db.execute("SELECT ts, role, text FROM events ORDER BY id DESC LIMIT 8").fetchall()
for e in list(rows)[::-1]:
    who = "他" if e["role"] == "user" else "她"
    print(f"  [{e['ts'][11:16]}] {who}：{e['text'][:40]!r}")

print("\n测试痕迹检查：")
for kw in ("抱抱我", "我今天真的很难过", "随便聊两句", "第0轮", "测试消息", "gate", "smoke"):
    hits = db.execute("SELECT COUNT(*) c FROM events WHERE text LIKE ?", (f"%{kw}%",)).fetchone()["c"]
    print(f"  {kw!r}: {hits}")
