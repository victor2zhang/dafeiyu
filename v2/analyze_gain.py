import json
import sqlite3

db = sqlite3.connect("/opt/dafeiyu-v2/data/v2.db")
db.row_factory = sqlite3.Row

rows = db.execute("SELECT before_json, after_json, ts FROM state_log ORDER BY id").fetchall()
keys = ["joy", "trust", "arousal", "fatigue", "grievance", "mood"]
print(f"共 {len(rows)} 次状态更新\n")

sums = {k: 0.0 for k in keys}
for r in rows:
    b = json.loads(r["before_json"])
    a = json.loads(r["after_json"])
    for k in keys:
        sums[k] += float(a.get(k) or 0) - float(b.get(k) or 0)

print("每轮平均变化：")
for k in keys:
    print(f"  {k:10} {sums[k] / len(rows):+.4f}")

print("\n关系（只看首末）：")
if rows:
    b0 = json.loads(rows[0]["before_json"])
    a1 = json.loads(rows[-1]["after_json"])
    for k in ("intimacy", "passion", "commitment"):
        print(f"  {k:10} {float(b0.get(k) or 0):.0f} → {float(a1.get(k) or 0):.0f}")

print("\n单轮最大变化（情绪）：")
mx = {k: 0.0 for k in keys}
for r in rows:
    b = json.loads(r["before_json"])
    a = json.loads(r["after_json"])
    for k in keys:
        d = abs(float(a.get(k) or 0) - float(b.get(k) or 0))
        mx[k] = max(mx[k], d)
for k in keys:
    print(f"  {k:10} {mx[k]:.3f}")
