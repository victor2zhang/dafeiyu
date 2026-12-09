import sqlite3
from collections import Counter

db = sqlite3.connect("/opt/dafeiyu-v2/data/v2.db")
db.row_factory = sqlite3.Row
rows = db.execute("SELECT text FROM events WHERE role='fish'").fetchall()

c = Counter()
for r in rows:
    segs = [s for s in r["text"].split("\n") if s.strip()]
    c[len(segs)] += 1

print("她的回复段数分布：")
total = sum(c.values())
for k in sorted(c):
    bar = "█" * c[k]
    print(f"  {k} 段: {c[k]:2} 条 {bar}")
print(f"  合计 {total} 条，平均 {sum(k*v for k, v in c.items())/total:.2f} 段")
