#!/bin/bash
# 按文件统计酒馆聊天量，找出真正在用的会话
ST=/home/ubuntu/myTavern/SillyTavern-release/data

python3 - "$ST" <<'PY'
import os, sys, json

root = sys.argv[1]
rows = []
for dirpath, _, files in os.walk(root):
    if "/chats/" not in dirpath + "/":
        continue
    for f in files:
        if not f.endswith(".jsonl"):
            continue
        p = os.path.join(dirpath, f)
        try:
            st = os.stat(p)
        except OSError:
            continue
        msgs = 0
        chars = 0
        try:
            with open(p, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    t = o.get("mes") or o.get("content") or ""
                    if isinstance(t, str) and t:
                        msgs += 1
                        chars += len(t)
        except OSError:
            continue
        rows.append((st.st_mtime, p.replace(root + "/", ""), msgs, chars))

rows.sort(reverse=True)
print(f"{'最后改动':<18}{'消息':>6}{'字符':>9}  文件")
for mtime, path, msgs, chars in rows[:12]:
    import datetime
    ts = datetime.datetime.fromtimestamp(mtime).strftime("%m-%d %H:%M")
    print(f"{ts:<18}{msgs:>6}{chars:>9}  {path[:70]}")

total_msgs = sum(r[2] for r in rows)
total_chars = sum(r[3] for r in rows)
print()
print(f"全部会话：{len(rows)} 个文件，{total_msgs} 条消息，{total_chars} 字符")
tok_out = total_chars * 0.7
print(f"粗估输出 token ≈ {int(tok_out):,}")
print(f"粗估输入 token（按 6 倍上下文重发）≈ {int(tok_out*6):,}")
in_cost = tok_out * 6 * 0.15 / 1e6
out_cost = tok_out * 0.50 / 1e6
print(f"按 GLM-5.3 Flash 计价 ≈ ${in_cost + out_cost:.3f}")
print(f"按 GLM-5.3 计价      ≈ ${tok_out*6*1.4/1e6 + tok_out*4.4/1e6:.3f}")
PY
